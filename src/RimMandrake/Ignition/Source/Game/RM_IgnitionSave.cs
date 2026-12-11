// Save and load of the kernels' snapshots (plan.md §Settings, save and load: front and pending heat links, active ember
// flights and randomness). Each record is one invariant-culture string line, so a save stays readable and compact.
using System.Collections.Generic;
using System.Globalization;
using HarmonyLib;
using Verse;

namespace RimMandrake.Ignition
{
    internal static class RM_IgnitionSave
    {
        private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

        public static string D(double v) => v.ToString("R", Inv);
        public static double P(string s) => double.Parse(s, Inv);

        public static void LookFireEdge(RM_IgnitionMapComponent c)
        {
            FireEdgeSnapshot snap = default(FireEdgeSnapshot);
            List<string> fires = null, links = null, ignited = null;
            string head = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                snap = c.fireEdge.SaveState();
                fires = new List<string>();
                foreach (FireEdgeSavedBurn b in snap.ActiveFires)
                    fires.Add(string.Join(";", b.Cell.X, b.Cell.Y, D(b.Burn.Born), D(b.Burn.StartsAt), D(b.Burn.Ends), (int)b.Burn.Fuel, Esc(b.Burn.Cause), Esc(b.Burn.ActorId)));
                links = new List<string>();
                foreach (FireEdgeSavedLink l in snap.PendingLinks)
                    links.Add(string.Join(";", l.Source.X, l.Source.Y, l.Target.X, l.Target.Y, D(l.Link.Began), D(l.Link.Duration), D(l.Link.Credit)));
                ignited = new List<string>();
                foreach (Cell2 g in snap.IgnitedHistory) ignited.Add(g.X + ";" + g.Y);
                head = string.Join(";", snap.HasWind ? 1 : 0, D(snap.LastWind.Strength), D(snap.LastWind.BearingDegrees), D(snap.LastWind.Vx), D(snap.LastWind.Vy), snap.LastWind.IsCalm ? 1 : 0, snap.NextSerial, D(snap.Pace));
            }
            Scribe_Values.Look(ref head, "fireEdgeHead");
            Scribe_Collections.Look(ref fires, "fireEdgeFires", LookMode.Value);
            Scribe_Collections.Look(ref links, "fireEdgeLinks", LookMode.Value);
            Scribe_Collections.Look(ref ignited, "fireEdgeIgnited", LookMode.Value);
            if (Scribe.mode != LoadSaveMode.LoadingVars || head == null) return;
            string[] h = head.Split(';');
            snap = new FireEdgeSnapshot
            {
                Pace = h.Length > 7 ? P(h[7]) : 1.0,
                HasWind = h[0] == "1",
                LastWind = new WindSample(P(h[1]), P(h[2]), P(h[3]), P(h[4]), h[5] == "1"),
                NextSerial = long.Parse(h[6], Inv),
                ActiveFires = new List<FireEdgeSavedBurn>(),
                PendingLinks = new List<FireEdgeSavedLink>(),
                IgnitedHistory = new List<Cell2>(),
            };
            if (fires != null)
                foreach (string s in fires)
                {
                    string[] f = s.Split(';');
                    snap.ActiveFires.Add(new FireEdgeSavedBurn
                    {
                        Cell = new Cell2(int.Parse(f[0]), int.Parse(f[1])),
                        Burn = new BurnRecord(P(f[2]), P(f[3]), P(f[4]), (FuelKind)int.Parse(f[5]), Un(f[6]), Un(f[7])),
                    });
                }
            if (links != null)
                foreach (string s in links)
                {
                    string[] f = s.Split(';');
                    snap.PendingLinks.Add(new FireEdgeSavedLink
                    {
                        Source = new Cell2(int.Parse(f[0]), int.Parse(f[1])),
                        Target = new Cell2(int.Parse(f[2]), int.Parse(f[3])),
                        Link = new HeatLink(P(f[4]), P(f[5]), P(f[6])),
                    });
                }
            if (ignited != null)
                foreach (string s in ignited)
                {
                    string[] f = s.Split(';');
                    snap.IgnitedHistory.Add(new Cell2(int.Parse(f[0]), int.Parse(f[1])));
                }
            c.fireEdge.LoadState(snap);
        }

        public static void LookEmbers(RM_IgnitionMapComponent c)
        {
            string head = null;
            List<string> flights = null, sources = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                EmberSnapshot snap = c.embers.SaveState();
                WindSample wind = c.lastFireWind;
                head = string.Join(";", D(snap.WindX), D(snap.WindY), snap.NextSerial, snap.RngState.ToString(Inv),
                    D(snap.DriftScale), c.hasLastFireWind ? 1 : 0,
                    D(wind.Strength), D(wind.BearingDegrees), D(wind.Vx), D(wind.Vy), wind.IsCalm ? 1 : 0);
                flights = new List<string>();
                foreach (EmberFlight f in snap.Flights)
                    flights.Add(string.Join(";", f.Serial, f.Source.X, f.Source.Y, f.LaunchedTick, f.LandsTick, D(f.Heat), D(f.ScatterX), D(f.ScatterY), D(f.WindXAtLaunch), D(f.WindYAtLaunch), D(f.Roll), Esc(f.Cause), Esc(f.ActorId), D(f.LocalX), D(f.LocalY), D(f.Loft)));
                sources = new List<string>();
                foreach (EmberSourceSchedule s in snap.Sources)
                    sources.Add(string.Join(";", s.WhenTick, s.Cell.X, s.Cell.Y, D(s.BornTick)));
            }
            Scribe_Values.Look(ref head, "emberHead");
            Scribe_Collections.Look(ref flights, "emberFlights", LookMode.Value);
            Scribe_Collections.Look(ref sources, "emberSources", LookMode.Value);
            if (Scribe.mode != LoadSaveMode.LoadingVars || head == null) return;
            string[] h = head.Split(';');
            c.hasLastFireWind = h.Length > 10 && h[5] == "1";
            c.lastFireWind = c.hasLastFireWind
                ? new WindSample(P(h[6]), P(h[7]), P(h[8]), P(h[9]), h[10] == "1")
                : default(WindSample);
            var snap2 = new EmberSnapshot
            {
                DriftScale = h.Length > 4 ? P(h[4]) : 1.0,
                WindX = P(h[0]),
                WindY = P(h[1]),
                NextSerial = long.Parse(h[2], Inv),
                RngState = ulong.Parse(h[3], Inv),
                Flights = new List<EmberFlight>(),
                Sources = new List<EmberSourceSchedule>(),
            };
            if (flights != null)
                foreach (string s in flights)
                {
                    string[] f = s.Split(';');
                    snap2.Flights.Add(new EmberFlight
                    {
                        Serial = long.Parse(f[0], Inv),
                        Source = new Cell2(int.Parse(f[1]), int.Parse(f[2])),
                        LaunchedTick = int.Parse(f[3]),
                        LandsTick = int.Parse(f[4]),
                        Heat = P(f[5]),
                        ScatterX = P(f[6]),
                        ScatterY = P(f[7]),
                        WindXAtLaunch = P(f[8]),
                        WindYAtLaunch = P(f[9]),
                        Roll = P(f[10]),
                        Cause = Un(f[11]),
                        ActorId = Un(f[12]),
                        LocalX = f.Length > 14 ? P(f[13]) : 0.0,
                        LocalY = f.Length > 14 ? P(f[14]) : 0.0,
                        Loft = f.Length > 15 ? P(f[15]) : 0.0,
                    });
                }
            if (sources != null)
                foreach (string s in sources)
                {
                    string[] f = s.Split(';');
                    snap2.Sources.Add(new EmberSourceSchedule { WhenTick = int.Parse(f[0]), Cell = new Cell2(int.Parse(f[1]), int.Parse(f[2])), BornTick = P(f[3]) });
                }
            c.embers.LoadState(snap2);
        }

        private static string Esc(string s) => (s ?? "unknown").Replace(";", ",");
        private static string Un(string s) => string.IsNullOrEmpty(s) ? "unknown" : s;
        internal static string EscPublic(string s) => Esc(s);
        internal static string UnPublic(string s) => Un(s);
    }
    /// <summary>Saves made before an Ignition handoff carry classes that the handoff removed from another mod. Each retired
    /// class name loads as an inert component that leaves the map once loading ends, so an older save (the dev-start world
    /// saves, the stage maps) loads with no "Can't load abstract class" error. Ignition visit 1, 2026-12-11: every load of a
    /// save made before dbb3ca19ed5 (Environmental Hazards' smoke column removed for Ignition 0.2.0) or before 74758fafc05
    /// (Pyrelands 0.3.0's foam path and smoke weather moved into Ignition) logged that error.</summary>
    [HarmonyPatch(typeof(BackCompatibility), nameof(BackCompatibility.GetBackCompatibleType))]
    internal static class RM_RetiredClasses
    {
        internal static readonly Dictionary<string, System.Type> Retired = new Dictionary<string, System.Type>
        {
            { "RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn", typeof(RM_RetiredMapComponent) },
            // Pyrelands 0.3.0's Ignition handoff (74758fafc05): its foam path and smoke weather moved into Ignition
            { "RimMandrake.Pyrelands.MapComponent_RM_FoamPath", typeof(RM_RetiredMapComponent) },
            { "RimMandrake.Pyrelands.MapComponent_RM_SmokeWeather", typeof(RM_RetiredMapComponent) },
        };

        public static void Postfix(System.Type baseType, string providedClassName, ref System.Type __result)
        {
            if (__result != null || providedClassName == null) return;
            if (Retired.TryGetValue(providedClassName, out System.Type t) && baseType.IsAssignableFrom(t)) __result = t;
        }
    }

    /// <summary>The stand-in for a retired map component: saves nothing, does nothing, and removes itself from the map once
    /// the load has finished (never inside MapComponentUtility's index loop).</summary>
    public class RM_RetiredMapComponent : MapComponent
    {
        public RM_RetiredMapComponent(Map map) : base(map) { }

        public override void FinalizeInit()
        {
            Map m = map;
            MapComponent me = this;
            LongEventHandler.ExecuteWhenFinished(() => m.components.Remove(me));
        }
    }
}
