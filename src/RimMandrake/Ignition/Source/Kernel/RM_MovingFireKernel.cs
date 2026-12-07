// Pure C# incoming-fire edge chooser and Fire pace rule (bar incoming_fire_from_upwind, Ignition 0.2.0).
// Bar: "When a mod announces an incoming fire, the player sees it come in from the upwind edge, and the warning points
// at the fire that took. With no safe upwind edge the fire waits."
// Also hosts the Fire pace slider math (default 1.0 = Ignition 0.1.0 passed pace). Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public enum IncomingFireStatus
    {
        Lit,
        Disabled,
        WaitingNoUpwindFuel,
        WaitingNoCandidates,
    }

    public static class RM_MovingFireKernel
    {
        /// <summary>Default fire pace (matches Ignition 0.1.0 passed pace).</summary>
        public const double DefaultFirePace = 1.0;
        public const double MinFirePace = 0.25;
        public const double MaxFirePace = 2.5;

        /// <summary>Effective spread pace from Mod Settings (clamped to [MinFirePace, MaxFirePace], default 1.0).</summary>
        public static double EffectiveFirePace(RM_IgnitionSettingsData settings)
        {
            if (settings == null) return DefaultFirePace;
            double p = settings.FirePace;
            if (double.IsNaN(p) || double.IsInfinity(p) || p <= 0.0) return DefaultFirePace;
            return IgnitionMath.Clamp(p, MinFirePace, MaxFirePace);
        }

        /// <summary>Selects a safe upwind fuelled edge cell for an incoming fire announced by another mod (e.g. Pyrelands).
        /// - When incomingFiresEnabled is false: returns Disabled so the declaring mod sends no warning.
        /// - When wind is blowing: picks the best eligible fuelled cell on the upwind edge
        ///   (the side of the candidates' area that faces the wind, and on it dot with -wind >=
        ///   RM_FireEdgeKernel.UpwindEdgeMinAlignment, about 46 degrees either side of upwind).
        ///   If no upwind edge cell has eligible fuel, returns WaitingNoUpwindFuel so the fire waits.
        /// - When wind is calm: prefers an eligible cell on the declared prevailing upwind edge if prevailing is enabled;
        ///   otherwise any eligible fuelled edge cell may serve.</summary>
        public static bool SelectIncomingEdge(
            IIgnitionMap map,
            RM_FireEdgeKernel edge,
            WindSample wind,
            PrevailingWindSpec prevailing,
            IReadOnlyList<Cell2> candidates,
            Cell2 centre,
            bool incomingFiresEnabled,
            out Cell2 selected,
            out IncomingFireStatus status)
        {
            selected = default(Cell2);
            if (!incomingFiresEnabled)
            {
                status = IncomingFireStatus.Disabled;
                return false;
            }
            if (map == null || edge == null || candidates == null || candidates.Count == 0)
            {
                status = IncomingFireStatus.WaitingNoCandidates;
                return false;
            }

            if (!wind.IsCalm && wind.Strength > 0.0)
            {
                if (edge.TrySelectSafeEdgeIgnition(map, wind, candidates, centre, out selected))
                {
                    status = IncomingFireStatus.Lit;
                    return true;
                }
                status = IncomingFireStatus.WaitingNoUpwindFuel;
                return false;
            }

            // Calm air: if a biome declared a prevailing bearing, prefer its upwind edge first; else any fuelled edge serves.
            if (prevailing.Enabled)
            {
                WindSample prevWind = new WindSample(1.0, prevailing.BearingDegrees);
                if (edge.TrySelectSafeEdgeIgnition(map, prevWind, candidates, centre, out selected))
                {
                    status = IncomingFireStatus.Lit;
                    return true;
                }
            }

            if (edge.TrySelectSafeEdgeIgnition(map, wind, candidates, centre, out selected))
            {
                status = IncomingFireStatus.Lit;
                return true;
            }

            status = IncomingFireStatus.WaitingNoUpwindFuel;
            return false;
        }

        /// <summary>Selects the safe upwind edge cell and lights it through the moving edge, returning the exact lit cell
        /// so the caller's warning points directly at the fire that took.</summary>
        public static bool TryStartIncomingFire(
            IIgnitionMap map,
            RM_FireEdgeKernel edge,
            WindSample wind,
            PrevailingWindSpec prevailing,
            IReadOnlyList<Cell2> candidates,
            Cell2 centre,
            double nowTick,
            RM_IgnitionSettingsData settings,
            string cause,
            string actorId,
            Action<Cell2, BurnRecord> onIgnited,
            out Cell2 litCell,
            out IncomingFireStatus status)
        {
            bool enabled = settings == null || settings.IncomingFiresEnabled;
            if (!SelectIncomingEdge(map, edge, wind, prevailing, candidates, centre, enabled, out Cell2 pick, out status))
            {
                litCell = default(Cell2);
                return false;
            }
            if (!edge.Light(map, pick, nowTick, wind, 0.1, string.IsNullOrEmpty(cause) ? "incoming_fire" : cause,
                string.IsNullOrEmpty(actorId) ? "unknown" : actorId, onIgnited))
            {
                litCell = default(Cell2);
                status = IncomingFireStatus.WaitingNoUpwindFuel;
                return false;
            }
            litCell = pick;
            status = IncomingFireStatus.Lit;
            return true;
        }
    }
}
