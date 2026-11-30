using System.Collections.Generic;

namespace RimMandrake.GimmeSomeSlack.Core
{
    /// <summary>Where a cord may enter a device: the cord-entry contract of Gimme Some Slack (the mixed-mod rule,
    /// design/RimMandrake/standing_rulings.md §A need that crosses two mods; item RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE).
    /// Owner 2026-11-29: "The electric cables need to go into pipe devices like pumps that take pipe connections in all
    /// directions from diagonals... otherwise they look like they come in through a pipe connector and it looks very odd."
    /// selftest_gss_cord_entry_census.py reads this file's enum, PortClear and Default: keep their shapes.</summary>
    public enum CordEntryMode
    {
        /// <summary>The slide-under rule (CORD_PLUG_FIX_FINDS_THE_PIPE_SLOT): off the cell-edge midpoint, SlideFrac into the cell.</summary>
        Side,
        /// <summary>At a cell corner of the footprint, on a 45 degree diagonal, on every path: a conduit run under the device
        /// included. Never at a cell-edge midpoint, where a pipe port sits on a device that takes pipes from every side.</summary>
        Corners
    }

    /// <summary>The Verse-free half of the contract: which defs declared which mode (filled once after the defs load, by
    /// CordEntryExtension on the game side; by the selftest offline). Defs never change after load.</summary>
    public static class CordEntry
    {
        /// <summary>The mode of a def that carries no declaration.</summary>
        public static readonly CordEntryMode Default = CordEntryMode.Side;

        /// <summary>The modes that keep a cord off every cell-edge midpoint: the only ones allowed on a pipe device.</summary>
        public static readonly CordEntryMode[] PortClear = { CordEntryMode.Corners };

        private static readonly HashSet<string> corners = new HashSet<string>();

        /// <summary>Record one def's declared mode.</summary>
        public static void Declare(string defName, CordEntryMode mode)
        {
            if (string.IsNullOrEmpty(defName)) return;
            if (mode == CordEntryMode.Corners) corners.Add(defName);
            else corners.Remove(defName);
        }

        /// <summary>Forget every declaration (selftests).</summary>
        public static void Clear() => corners.Clear();

        /// <summary>How many defs declared Corners (state read for the probe).</summary>
        public static int CornerCount => corners.Count;

        /// <summary>Whether a cord into this def enters at a corner.</summary>
        public static bool AtCorners(string defName) => defName != null && corners.Contains(defName);
    }
}
