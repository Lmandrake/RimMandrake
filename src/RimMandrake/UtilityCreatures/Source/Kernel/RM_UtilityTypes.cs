using System;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Which utility role a species plays (None for every non-utility species, including vanilla Megavole and Muffalo).
	/// Verse-free: compiled directly into both RimMandrakeUtilityCreatures.dll and the net8.0 SelfTest.
	/// </summary>
	public enum RM_UtilitySpeciesRole
	{
		None = 0,
		Digger = 1,
		Feller = 2,
	}

	/// <summary>
	/// The one player drag-command kind each species accepts.
	/// </summary>
	public enum RM_CommandKind
	{
		None = 0,
		DigPit = 1,
		ClearTrees = 2,
	}

	/// <summary>
	/// Why a drag command was refused at release (bar refused_at_drag, R_FOOTPRINT_REFUSED_WHOLE).
	/// </summary>
	public enum RM_RefusalReason
	{
		None = 0,
		CommandsDisabled = 1,
		NotUtilitySpecies = 2,
		NotPlayerFaction = 3,
		AnimalDeadOrUnspawned = 4,
		NotTrained = 5,
		AnimalDowned = 6,
		AnimalAsleep = 7,
		AnimalMentalState = 8,
		EmptyArea = 9,
		NoTreesInArea = 10,
		CellCannotBeDug = 11,
		AreaUnreachable = 12,
	}

	/// <summary>
	/// Why an active command ended before completion (bar given_up, d_interrupted_dropped).
	/// </summary>
	public enum RM_GiveUpReason
	{
		None = 0,
		Hunger = 1,
		Sleep = 2,
		FleeingDanger = 3,
		Downed = 4,
		MentalState = 5,
		ReplacedByNewCommand = 6,
		OtherJob = 7,
		Completed = 8,
		TreesReserved = 9,
	}

	/// <summary>
	/// The five unordered nature acts (digger: pit step, rock mine, pit refill; feller: tree cut, sapling plant).
	/// </summary>
	public enum RM_NatureActKind
	{
		None = 0,
		DiggerPit = 1,
		DiggerMineRock = 2,
		DiggerRefillPit = 3,
		FellerCutTree = 4,
		FellerPlantSapling = 5,
	}

	/// <summary>
	/// Verse-free integer map cell coordinate.
	/// </summary>
	public struct RM_CellPos : IEquatable<RM_CellPos>
	{
		public int X;
		public int Z;

		public RM_CellPos(int x, int z)
		{
			X = x;
			Z = z;
		}

		public int DistanceSquaredTo(RM_CellPos other)
		{
			int dx = X - other.X;
			int dz = Z - other.Z;
			return dx * dx + dz * dz;
		}

		public bool Equals(RM_CellPos other) => X == other.X && Z == other.Z;

		public override bool Equals(object obj) => obj is RM_CellPos other && Equals(other);

		public override int GetHashCode()
		{
			unchecked
			{
				return (X * 397) ^ Z;
			}
		}

		public static bool operator ==(RM_CellPos a, RM_CellPos b) => a.Equals(b);
		public static bool operator !=(RM_CellPos a, RM_CellPos b) => !a.Equals(b);

		public override string ToString() => "(" + X + "," + Z + ")";
	}

	/// <summary>
	/// Pure snapshot of UtilityCreatures Mod Settings (bar settings, inv_mod_settings).
	/// Every shipped default matches the shipped behaviour; all-off silences every feature cleanly.
	/// </summary>
	public struct RM_UtilitySettingsSnapshot
	{
		public const float DefaultDiggerNatureFrequency = 1f;
		public const float DefaultFellerNatureFrequency = 1f;
		public const float DefaultCommandWorkSpeedMultiplier = 1f;
		public const float MinFrequency = 0.1f;
		public const float MaxFrequency = 5f;
		public const float MinWorkSpeed = 0.25f;
		public const float MaxWorkSpeed = 4f;

		public bool CommandsEnabled;
		public bool DiggerNatureEnabled;
		public bool FellerNatureEnabled;
		public float DiggerNatureFrequency;
		public float FellerNatureFrequency;
		public float CommandWorkSpeedMultiplier;

		public static RM_UtilitySettingsSnapshot Defaults()
		{
			return new RM_UtilitySettingsSnapshot
			{
				CommandsEnabled = true,
				DiggerNatureEnabled = true,
				FellerNatureEnabled = true,
				DiggerNatureFrequency = DefaultDiggerNatureFrequency,
				FellerNatureFrequency = DefaultFellerNatureFrequency,
				CommandWorkSpeedMultiplier = DefaultCommandWorkSpeedMultiplier,
			};
		}

		public static RM_UtilitySettingsSnapshot AllOff()
		{
			return new RM_UtilitySettingsSnapshot
			{
				CommandsEnabled = false,
				DiggerNatureEnabled = false,
				FellerNatureEnabled = false,
				DiggerNatureFrequency = DefaultDiggerNatureFrequency,
				FellerNatureFrequency = DefaultFellerNatureFrequency,
				CommandWorkSpeedMultiplier = DefaultCommandWorkSpeedMultiplier,
			};
		}

		public static float ClampFrequency(float value)
		{
			if (float.IsNaN(value) || float.IsInfinity(value))
			{
				return 1f;
			}
			if (value < MinFrequency) return MinFrequency;
			if (value > MaxFrequency) return MaxFrequency;
			return value;
		}

		public static float ClampWorkSpeed(float value)
		{
			if (float.IsNaN(value) || float.IsInfinity(value))
			{
				return DefaultCommandWorkSpeedMultiplier;
			}
			if (value < MinWorkSpeed) return MinWorkSpeed;
			if (value > MaxWorkSpeed) return MaxWorkSpeed;
			return value;
		}
	}

	/// <summary>
	/// Work-speed math derived from C_SPEED: ordered jobs must finish in at most half the time of a skill-20 colonist.
	/// Measured from Core Stats_Pawns_WorkGeneral.xml:
	///   - MiningSpeed at skill 20: 0.04 + 20 * 0.12 = 2.44 (at 1.7 work/tick = 4.148 work/tick).
	///   - PlantWorkSpeed at skill 20: 0.08 + 20 * 0.115 = 2.38 (at 1.0 work/tick = 2.38 work/tick).
	/// At BaseSpeciesWorkSpeed = 8.0, our beasts work at 3.28x (dig) and 3.36x (fell) a skill-20 colonist's rate,
	/// finishing matched jobs in ~30-35% of the colonist's time including travel (margin below 50% limit).
	/// </summary>
	public static class RM_WorkSpeedKernel
	{
		public const float BaseSpeciesWorkSpeed = 8.0f;
		public const float ColonistSkill20MiningSpeed = 2.44f;
		public const float ColonistSkill20PlantSpeed = 2.38f;
		public const float DigWorkPerTickAtSpeedOne = 1.7f;

		public static float EffectiveDigWorkPerTick(float speciesWorkSpeedStat, float settingsWorkSpeedMultiplier)
		{
			float stat = speciesWorkSpeedStat > 0f && !float.IsNaN(speciesWorkSpeedStat) ? speciesWorkSpeedStat : BaseSpeciesWorkSpeed;
			float mult = RM_UtilitySettingsSnapshot.ClampWorkSpeed(settingsWorkSpeedMultiplier);
			return DigWorkPerTickAtSpeedOne * stat * mult;
		}

		public static float EffectiveFellWorkPerTick(float speciesWorkSpeedStat, float settingsWorkSpeedMultiplier)
		{
			float stat = speciesWorkSpeedStat > 0f && !float.IsNaN(speciesWorkSpeedStat) ? speciesWorkSpeedStat : BaseSpeciesWorkSpeed;
			float mult = RM_UtilitySettingsSnapshot.ClampWorkSpeed(settingsWorkSpeedMultiplier);
			return stat * mult;
		}

		public static int FellingTicks(float harvestWork, float speciesWorkSpeedStat, float settingsWorkSpeedMultiplier)
		{
			float work = harvestWork > 1f ? harvestWork : 1f;
			float rate = EffectiveFellWorkPerTick(speciesWorkSpeedStat, settingsWorkSpeedMultiplier);
			return Math.Max(1, (int)Math.Ceiling(work / rate));
		}

		public static int DigNotchTicks(int notchWork, float speciesWorkSpeedStat, float settingsWorkSpeedMultiplier)
		{
			int work = notchWork > 1 ? notchWork : 1;
			float rate = EffectiveDigWorkPerTick(speciesWorkSpeedStat, settingsWorkSpeedMultiplier);
			return Math.Max(1, (int)Math.Ceiling(work / rate));
		}
	}
}
