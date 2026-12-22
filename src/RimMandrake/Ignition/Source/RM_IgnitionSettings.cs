// RimWorld ModSettings UI and Scribe persistence skeleton for RimMandrake: Ignition.
// Mirrors RM_IgnitionSettingsData (pure C#) with one plain on/off toggle per major effect (all default ON)
// plus the named wind/smoke/shimmer tuning controls in design/concepts/Ignition/plan.md §Settings, save and load.
// NOTE: Compiles against RimWorld/Verse on Archmagi (Windows); pure kernel behavior is tested offline via RM_IgnitionSettingsData.
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public class RM_IgnitionSettings : ModSettings
    {
        // Plain on/off switches — all default ON per plan.md §Settings, save and load.
        // Embers ride movingFireEnabled ("Embers ride the moving fire switch. When fire is on, every fire has them.")
        public static bool windEnabled = true;
        public static bool movingFireEnabled = true;
        public static bool fireWeatherEnabled = true;
        public static bool fireOrdersEnabled = true;
        public static bool hotWallsEnabled = true;
        public static bool smokeAndVentilationEnabled = true;
        public static bool breathingAndEyesEnabled = true;
        public static bool smokeCoverEnabled = true;
        public static bool gasDriftAndFansEnabled = true;
        public static bool blastAftermathEnabled = true;
        public static bool ashEnabled = true;
        public static bool redSunEnabled = true;
        public static bool shimmerEnabled = true;
        public static bool sootEnabled = true;
        public static bool ashStormEnabled = true;
        public static bool foamPathEnabled = true;
        public static bool fireSenseEnabled = true;
        public static bool mealBeforeFireDutyEnabled = true;
        public static bool incomingFiresEnabled = true;
        public static bool fireStartMarkEnabled = false;   // the owner, 2026-12-20: reads as a debug marker; off unless asked for
        public static bool windReadoutEnabled = true;
        public static bool embersEnabled = true;
        /// <summary>0.1.5: burning fuel that its mod declares violent (FlowWorks's chemfuel) burns as a violent fire.</summary>
        public static bool violentFuelFireEnabled = true;

        /// <summary>0.2.0: ten kinds of fire. The look (off: RimWorld's own fire) and the burning (off: every fire burns alike).</summary>
        public static bool fireKindsLookEnabled = true;
        public static bool fireKindsBehaviourEnabled = true;

        // Tuning controls — defaults equal shipped behaviour.
        public static float windStrengthScale = 1.0f;
        public static bool prevailingBearingOverrideEnabled = false;
        public static float prevailingBearingDegrees = 0.0f;
        public static float prevailingBearingBias = 0.35f;
        public static float firePace = 1.0f;
        public static float smokeDangerScale = 1.0f;
        public static float ventilationScale = 1.0f;
        public static float shimmerStrength = 1.0f;
        public static float violentFireHeatScale = 1.0f;
        public static float fireKindSizeScale = 1.0f;
        public static float chemfuelFlameScale = 1.0f;
        public static float fireKindLightScale = 1.0f;
        public static float fireKindHeatScale = 1.0f;
        public static float fireKindDurationScale = 1.0f;
        public static float splashBurnScale = 1.0f;

        public static RM_IgnitionSettingsData ToKernelSettings()
        {
            return new RM_IgnitionSettingsData
            {
                WindEnabled = windEnabled,
                MovingFireEnabled = movingFireEnabled,
                FireWeatherEnabled = fireWeatherEnabled,
                FireOrdersEnabled = fireOrdersEnabled,
                HotWallsEnabled = hotWallsEnabled,
                SmokeAndVentilationEnabled = smokeAndVentilationEnabled,
                BreathingAndEyesEnabled = breathingAndEyesEnabled,
                SmokeCoverEnabled = smokeCoverEnabled,
                GasDriftAndFansEnabled = gasDriftAndFansEnabled,
                BlastAftermathEnabled = blastAftermathEnabled,
                AshEnabled = ashEnabled,
                RedSunEnabled = redSunEnabled,
                ShimmerEnabled = shimmerEnabled,
                SootEnabled = sootEnabled,
                AshStormEnabled = ashStormEnabled,
                FoamPathEnabled = foamPathEnabled,
                FireSenseEnabled = fireSenseEnabled,
                MealBeforeFireDutyEnabled = mealBeforeFireDutyEnabled,
                IncomingFiresEnabled = incomingFiresEnabled,
                FireStartMarkEnabled = fireStartMarkEnabled,
                EmbersEnabled = embersEnabled,
                WindStrengthScale = windStrengthScale,
                PrevailingBearingOverrideEnabled = prevailingBearingOverrideEnabled,
                PrevailingBearingDegrees = prevailingBearingDegrees,
                PrevailingBearingBias = prevailingBearingBias,
                FirePace = firePace,
                SmokeDangerScale = smokeDangerScale,
                VentilationScale = ventilationScale,
                ShimmerStrength = shimmerStrength,
            };
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref windEnabled, "windEnabled", true);
            Scribe_Values.Look(ref movingFireEnabled, "movingFireEnabled", true);
            Scribe_Values.Look(ref fireWeatherEnabled, "fireWeatherEnabled", true);
            Scribe_Values.Look(ref fireOrdersEnabled, "fireOrdersEnabled", true);
            Scribe_Values.Look(ref hotWallsEnabled, "hotWallsEnabled", true);
            Scribe_Values.Look(ref smokeAndVentilationEnabled, "smokeAndVentilationEnabled", true);
            Scribe_Values.Look(ref breathingAndEyesEnabled, "breathingAndEyesEnabled", true);
            Scribe_Values.Look(ref smokeCoverEnabled, "smokeCoverEnabled", true);
            Scribe_Values.Look(ref gasDriftAndFansEnabled, "gasDriftAndFansEnabled", true);
            Scribe_Values.Look(ref blastAftermathEnabled, "blastAftermathEnabled", true);
            Scribe_Values.Look(ref ashEnabled, "ashEnabled", true);
            Scribe_Values.Look(ref redSunEnabled, "redSunEnabled", true);
            Scribe_Values.Look(ref shimmerEnabled, "shimmerEnabled", true);
            Scribe_Values.Look(ref sootEnabled, "sootEnabled", true);
            Scribe_Values.Look(ref ashStormEnabled, "ashStormEnabled", true);
            Scribe_Values.Look(ref foamPathEnabled, "foamPathEnabled", true);
            Scribe_Values.Look(ref fireSenseEnabled, "fireSenseEnabled", true);
            Scribe_Values.Look(ref mealBeforeFireDutyEnabled, "mealBeforeFireDutyEnabled", true);
            Scribe_Values.Look(ref incomingFiresEnabled, "incomingFiresEnabled", true);
            Scribe_Values.Look(ref fireStartMarkEnabled, "fireStartMarkEnabledV2", false);
            Scribe_Values.Look(ref windReadoutEnabled, "windReadoutEnabled", true);
            Scribe_Values.Look(ref embersEnabled, "embersEnabled", true);

            Scribe_Values.Look(ref windStrengthScale, "windStrengthScale", 1.0f);
            Scribe_Values.Look(ref prevailingBearingOverrideEnabled, "prevailingBearingOverrideEnabled", false);
            Scribe_Values.Look(ref prevailingBearingDegrees, "prevailingBearingDegrees", 0.0f);
            Scribe_Values.Look(ref prevailingBearingBias, "prevailingBearingBias", 0.35f);
            Scribe_Values.Look(ref firePace, "firePace", 1.0f);
            Scribe_Values.Look(ref smokeDangerScale, "smokeDangerScale", 1.0f);
            Scribe_Values.Look(ref ventilationScale, "ventilationScale", 1.0f);
            Scribe_Values.Look(ref shimmerStrength, "shimmerStrength", 1.0f);
            Scribe_Values.Look(ref violentFuelFireEnabled, "violentFuelFireEnabled", true);
            Scribe_Values.Look(ref violentFireHeatScale, "violentFireHeatScale", 1.0f);
            Scribe_Values.Look(ref fireKindsLookEnabled, "fireKindsLookEnabled", true);
            Scribe_Values.Look(ref fireKindsBehaviourEnabled, "fireKindsBehaviourEnabled", true);
            Scribe_Values.Look(ref fireKindSizeScale, "fireKindSizeScale", 1.0f);
            Scribe_Values.Look(ref chemfuelFlameScale, "chemfuelFlameScale", 1.0f);
            Scribe_Values.Look(ref fireKindLightScale, "fireKindLightScale", 1.0f);
            Scribe_Values.Look(ref fireKindHeatScale, "fireKindHeatScale", 1.0f);
            Scribe_Values.Look(ref fireKindDurationScale, "fireKindDurationScale", 1.0f);
            Scribe_Values.Look(ref splashBurnScale, "splashBurnScale", 1.0f);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                fireKindSizeScale = Mathf.Clamp(fireKindSizeScale, 0.5f, 2f);
                chemfuelFlameScale = Mathf.Clamp(chemfuelFlameScale, 0.5f, 2f);
                fireKindLightScale = Mathf.Clamp(fireKindLightScale, 0.25f, 2f);
                fireKindHeatScale = Mathf.Clamp(fireKindHeatScale, 0f, 3f);
                fireKindDurationScale = Mathf.Clamp(fireKindDurationScale, 0.25f, 4f);
                splashBurnScale = Mathf.Clamp(splashBurnScale, 0.25f, 4f);
            }
        }

        // Must remain the LAST static field initialiser so SnapshotDefaults captures every shipped default.
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(RM_IgnitionSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
            {
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            }
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(RM_IgnitionSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v))
                    f.SetValue(null, v);
            }
        }

        public static void ResetAll()
        {
            foreach (var kv in shippedDefaults)
            {
                FieldInfo f = typeof(RM_IgnitionSettings).GetField(kv.Key, BindingFlags.Public | BindingFlags.Static);
                if (f != null) f.SetValue(null, kv.Value);
            }
        }

        private static string searchQuery = "";
        private static readonly HashSet<string> collapsedSections = new HashSet<string>();
        private static Vector2 scrollPos;
        private static float viewHeight = 760f;
        // the look and the light the standing fires were last given: a change in this window reaches them at once
        private static bool appliedLook = true;
        private static float appliedLight = 1f;

        private static bool Group(Listing_Standard list, string title, RimMandrake.Shared.SettingScope scope, string[] names)
        {
            bool searching = !string.IsNullOrWhiteSpace(searchQuery);
            if (searching)
            {
                bool hit = RimMandrake.Shared.SettingsKitCore.Matches(title, searchQuery);
                foreach (string n in names)
                    if (!hit && RimMandrake.Shared.SettingsKitCore.Matches(n, searchQuery)) hit = true;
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
            list.Label(RimMandrake.Shared.SettingsKitCore.ScopeTag(scope) + " changes apply to what is on the map now");
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }

        public void DoWindowContents(Rect inRect)
        {
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            if (Group(list, "Wind and Fire", RimMandrake.Shared.SettingScope.Now, new[]
            {
                "windEnabled", "windStrengthScale", "prevailingBearingOverrideEnabled",
                "prevailingBearingDegrees", "prevailingBearingBias", "movingFireEnabled", "embersEnabled", "firePace",
                "fireWeatherEnabled", "fireOrdersEnabled", "hotWallsEnabled", "violentFuelFireEnabled", "violentFireHeatScale",
                "foamPathEnabled", "fireSenseEnabled", "mealBeforeFireDutyEnabled",
                "incomingFiresEnabled", "fireStartMarkEnabled", "windReadoutEnabled",
            }))
            {
                list.CheckboxLabeled("Wind enhancements and readers", ref windEnabled,
                    "Composed gusts, lulls, turning bearings and shared wind readers. Off: neutral vanilla-compatible wind.");
                list.Label("Wind strength scale: " + windStrengthScale.ToString("0.00") + "x");
                windStrengthScale = list.Slider(windStrengthScale, 0.25f, 2.5f);
                list.CheckboxLabeled("Override prevailing bearing", ref prevailingBearingOverrideEnabled,
                    "Bias ordinary weather wind toward a chosen bearing while still permitting sustained turns.");
                if (prevailingBearingOverrideEnabled)
                {
                    list.Label("Prevailing bearing: " + prevailingBearingDegrees.ToString("0") + " deg");
                    prevailingBearingDegrees = list.Slider(prevailingBearingDegrees, 0f, 359f);
                    list.Label("Prevailing bias: " + prevailingBearingBias.ToString("0.00"));
                    prevailingBearingBias = list.Slider(prevailingBearingBias, 0f, 1f);
                }
                list.CheckboxLabeled("Moving fire front and continuous embers", ref movingFireEnabled,
                    "Sparse wind-driven fuel front and airborne embers on every fire. Off: restores vanilla fire spread.");
                list.CheckboxLabeled("Embers", ref embersEnabled,
                    "Glowing orange embers rise from open fires (campfires, torches, braziers, pyres, burning plants, walls, furniture and pawns; never a stove or fireplace) and wink out; in wind some arc downwind and touch down on dry fuel, where they can start a fire. Indoors in a closed room they rise without wind. Needs the moving fire. Off: no embers and no ember-started fires.");
                list.Label("Fire pace: " + firePace.ToString("0.00") + "x");
                firePace = list.Slider(firePace, 0.25f, 2.5f);
                list.CheckboxLabeled("Firefoam path (automatic foam)", ref foamPathEnabled,
                    "A colonist carrying the firefoam sprayer automatically foams fire in their way while doing an ordered job. Off: manual aiming still works.");
                list.CheckboxLabeled("Fire sense (step away from fire)", ref fireSenseEnabled,
                    "Colonists avoid wandering into fire and step off cells that fire has reached or is about to reach. Off: vanilla pathing.");
                list.CheckboxLabeled("Meal before fire duty", ref mealBeforeFireDutyEnabled,
                    "An urgently hungry undrafted colonist eats before fighting fires on any map where a fire burns. Off: vanilla work priority.");
                list.CheckboxLabeled("Incoming fires from upwind", ref incomingFiresEnabled,
                    "Allows declared incoming fires to enter from a fuelled upwind edge. Off: incoming fires do not start and declaring mods send no warning.");
                list.CheckboxLabeled("Fire-start mark (off by default)", ref fireStartMarkEnabled,
                    "Leaves a selectable scorched mark at the start cell of a large fire naming what lit it. Off: no new marks placed.");
                list.CheckboxLabeled("Wind readout (bottom right)", ref windReadoutEnabled,
                    "Shows the wind's strength and direction under the temperature. Off: no wind line.");
                list.CheckboxLabeled("Local fire weather (inflow and lofting)", ref fireWeatherEnabled,
                    "Broad hot fronts draw nearby air inward and loft smoke. Off: background wind only.");
                list.CheckboxLabeled("Deliberate fire orders (direct light and burning rag)", ref fireOrdersEnabled,
                    "Player orders to light dry fuel or toss a burning rag. Off: hides added fire orders.");
                list.CheckboxLabeled("Hot wall heat conduction", ref hotWallsEnabled,
                    "Fierce fire conducts bounded heat through stone and metal walls. Off: walls stay cool on the far face.");
                list.CheckboxLabeled("Violent fuel fires (burning chemfuel)", ref violentFuelFireEnabled,
                    "Burning fuel that its own mod marks as violent (a lit chemfuel trench or pool in FlowWorks) burns as a violent fire: twisting, leaping flames and rolling dark smoke, twice the heat of a wood fire, and heat that radiates onto people several cells away (heatstroke close by). Off: it looks and heats as its own mod draws it.");
                if (violentFuelFireEnabled)
                {
                    list.Label("Violent fire heat: " + violentFireHeatScale.ToString("0.00") + "x  (how hot and how far its heat reaches)");
                    violentFireHeatScale = Mathf.Round(list.Slider(violentFireHeatScale, 0f, 2f) * 20f) / 20f;
                }
                list.GapLine();
            }

            if (Group(list, "Kinds of Fire", RimMandrake.Shared.SettingScope.Now, new[]
            {
                "fireKindsLookEnabled", "fireKindsBehaviourEnabled", "fireKindSizeScale", "chemfuelFlameScale", "fireKindLightScale",
                "fireKindHeatScale", "fireKindDurationScale", "splashBurnScale",
            }))
            {
                list.CheckboxLabeled("Each kind of fire has its own look", ref fireKindsLookEnabled,
                    "Grass, wood, flesh and green plants, cloth, chemfuel, oil and tar, gas, electrical, strange and exotic fires each have their own flame, size and light. Off: RimWorld's own fire for all of them.");
                if (fireKindsLookEnabled)
                {
                    list.Label("Flame size: " + fireKindSizeScale.ToString("0.00") + "x");
                    fireKindSizeScale = Mathf.Round(list.Slider(fireKindSizeScale, 0.5f, 2f) * 20f) / 20f;
                    list.Label("Chemfuel flame size: " + chemfuelFlameScale.ToString("0.00") + "x");
                    chemfuelFlameScale = Mathf.Round(list.Slider(chemfuelFlameScale, 0.5f, 2f) * 20f) / 20f;
                    list.Label("Reach of firelight: " + fireKindLightScale.ToString("0.00") + "x");
                    fireKindLightScale = Mathf.Round(list.Slider(fireKindLightScale, 0.25f, 2f) * 20f) / 20f;
                }
                list.CheckboxLabeled("Each kind of fire burns in its own way", ref fireKindsBehaviourEnabled,
                    "Each kind has its own growth, heat, burn time and smoke: grass is fast and brief, wood long and hot, cloth flares and is gone, chemfuel is the hottest, oil burns longest. Off: every fire burns alike, as before.");
                if (fireKindsBehaviourEnabled)
                {
                    list.Label("Heat of all kinds: " + fireKindHeatScale.ToString("0.00") + "x");
                    fireKindHeatScale = Mathf.Round(list.Slider(fireKindHeatScale, 0f, 3f) * 20f) / 20f;
                    list.Label("Burn time of every fire but grass: " + fireKindDurationScale.ToString("0.00") + "x");
                    fireKindDurationScale = Mathf.Round(list.Slider(fireKindDurationScale, 0.25f, 4f) * 20f) / 20f;
                }
                list.Label("Burn time of fuel splashed on a creature: " + splashBurnScale.ToString("0.00") + "x");
                splashBurnScale = Mathf.Round(list.Slider(splashBurnScale, 0.25f, 4f) * 20f) / 20f;
                list.GapLine();
            }

            if (Group(list, "Smoke, Rooms, Gas and Health", RimMandrake.Shared.SettingScope.Now, new[]
            {
                "smokeAndVentilationEnabled", "ventilationScale", "breathingAndEyesEnabled",
                "smokeDangerScale", "smokeCoverEnabled", "gasDriftAndFansEnabled",
            }))
            {
                list.CheckboxLabeled("Smoke plumes and indoor ventilation", ref smokeAndVentilationEnabled,
                    "Outdoor smoke puffs and roof-down indoor room smoke exchange. Off: stops new plumes and lets residual smoke clear.");
                list.Label("Ventilation exchange scale: " + ventilationScale.ToString("0.00") + "x");
                ventilationScale = list.Slider(ventilationScale, 0.25f, 2.5f);
                list.CheckboxLabeled("Breathing and eye irritation effects", ref breathingAndEyesEnabled,
                    "Coughing, eye sting, retreat warnings and smoke dose. Off: disables added smoke harm and clears residuals.");
                list.Label("Smoke danger scale: " + smokeDangerScale.ToString("0.00") + "x");
                smokeDangerScale = list.Slider(smokeDangerScale, 0.25f, 2.5f);
                list.CheckboxLabeled("Smoke line-of-sight cover", ref smokeCoverEnabled,
                    "Unions obscuring Ignition smoke with vanilla BlindSmoke for shot and turret checks. Off: vanilla BlindSmoke only.");
                list.CheckboxLabeled("Vanilla gas drift and powered fans", ref gasDriftAndFansEnabled,
                    "Drifts vanilla gas with wind and enables directional fan airflow. Off: vanilla stationary gas.");
                list.GapLine();
            }

            if (Group(list, "Blasts, Ash and Atmosphere", RimMandrake.Shared.SettingScope.Now, new[]
            {
                "blastAftermathEnabled", "sootEnabled", "ashEnabled", "ashStormEnabled", "redSunEnabled", "shimmerEnabled", "shimmerStrength",
            }))
            {
                list.CheckboxLabeled("Blast aftermath (lingering smoke, soot and ignition)", ref blastAftermathEnabled,
                    "Hot blasts leave air-path smoke, optional soot and exposed fuel ignition. Off: vanilla blast aftermath.");
                list.CheckboxLabeled("Soot on walls, floors, furniture and pawns", ref sootEnabled,
                    "A hot blast blackens the walls, doors, furniture and built floors near it (it stays until a colonist removes the paint, which gives back the paint they had, or repaints them) and the people and animals it catches (it wears off and washes off in rain or water; it does no harm). Off: no new soot.");
                list.CheckboxLabeled("Ash drift and supply burial", ref ashEnabled,
                    "Declared ash storms deposit ash depth and bury loose exposed items via Moving Dunes. Off: stops new fall while keeping buried payloads recoverable.");
                list.CheckboxLabeled("Ash storm (ash fall in a hard wind)", ref ashStormEnabled,
                    "An ash fall in a hard wind drives ash across the map in sheets and buries open paths and loose supplies faster; roofed ground stays clear. Off: an ash fall lays its ash the same in any wind.");
                list.CheckboxLabeled("Red sun optical tint", ref redSunEnabled,
                    "Warms sky, sunlight and lit water toward amber and red under thick smoke. Off: standard sky palette.");
                list.CheckboxLabeled("Local heat shimmer", ref shimmerEnabled,
                    "Local distortion above hot sunlit ground, fires, stoves, smelters and hot walls. Off: disables shimmer while leaving real heat unchanged.");
                list.Label("Heat shimmer strength: " + shimmerStrength.ToString("0.00") + "x");
                shimmerStrength = list.Slider(shimmerStrength, 0f, 2f);
                list.GapLine();
            }

            if ((appliedLook != fireKindsLookEnabled || appliedLight != fireKindLightScale) && Current.ProgramState == ProgramState.Playing)
            {
                appliedLook = fireKindsLookEnabled;
                appliedLight = fireKindLightScale;
                foreach (Map map in Find.Maps) RM_IgnitionMapComponent.Of(map)?.RefreshFireLights();
            }
            viewHeight = list.CurHeight + 24f;
            list.End();
            Widgets.EndScrollView();
        }
    }
}
