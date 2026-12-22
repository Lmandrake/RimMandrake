using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.RustCathedral.Hum
{
	// RUST_CATHEDRAL_MECHANICS_1 §3 -- "watched" pricing.
	//
	// WIRING STYLE: a Harmony postfix/prefix set, matching the precedent this
	// kit already set in §2 (src/RimUtinni/RustCathedralWalls/Source/
	// HarmonyPatch_GateLivePatternMetal.cs) rather than inventing a new one.
	// No new ThingComp is introduced: a comp would be visible on the info card, which ban 1 forbids: nothing the
	// player can read may say that killing a bolt is noticed.
	[StaticConstructorOnStartup]
	public static class RustCathedralHumHarmony
	{
		static RustCathedralHumHarmony()
		{
			RimMandrake.Shared.PatchApplier.Apply(new Harmony("mandrake.rut.rustcathedralhum"), typeof(RustCathedralHumHarmony).Assembly, "RimMandrake.RustCathedral.Hum");
		}
	}

	public static class RM_WatchedBolts
	{
		public const string LivingBoltDefName = "RM_LivingBolt";

		// INVENTED parameter, from the kit spec §3's own line: irritation +15 per kill.
		public const float KillIrritation = 15f;

		public static void NoteKill(Pawn bolt, DamageInfo? dinfo)
		{
			if (!RustCathedralHumSettings.BoltWatchedPricingActive)
			{
				return;
			}
			if (bolt?.def == null || bolt.def.defName != LivingBoltDefName)
			{
				return;
			}
			Map map = bolt.MapHeld;
			if (map == null)
			{
				return;
			}
			// Priced only when the colony did it. A bolt caught in a raider's crossfire is not charged to the player.
			Thing instigator = dinfo?.Instigator;
			Faction faction = instigator?.Faction;
			if (faction == null || !faction.IsPlayer)
			{
				return;
			}
			RM_MapComponent_BiomeAttitude.AddIrritation(map, KillIrritation);
		}
	}

	// Kill. A PREFIX, not a postfix, on purpose: by the time Kill returns the
	// pawn is despawned and its Map is gone, so the irritation would have
	// nowhere to land.
	[HarmonyPatch(typeof(Pawn), nameof(Pawn.Kill))]
	public static class HarmonyPatch_WatchedBolts_Kill
	{
		public static void Prefix(Pawn __instance, DamageInfo? dinfo)
		{
			RM_WatchedBolts.NoteKill(__instance, dinfo);
		}
	}
}
