// RimWorld Mod entrypoint skeleton for RimMandrake: Ignition (mandrake.rm.ignition).
// Hosts Mod Settings registration and Harmony bootstrap; gameplay wiring lands on Archmagi builder cards.
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public class RM_IgnitionMod : Mod
    {
        public static RM_IgnitionSettings Settings { get; private set; }

        public RM_IgnitionMod(ModContentPack content) : base(content)
        {
            Settings = GetSettings<RM_IgnitionSettings>();
            var harmony = new Harmony("mandrake.rm.ignition");
            harmony.PatchAll();
        }

        public override string SettingsCategory()
        {
            return "RimMandrake: Ignition";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            Settings.DoWindowContents(inRect);
        }
    }
}
