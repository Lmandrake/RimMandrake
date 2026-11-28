using System.Collections.Generic;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// RIMMANDRAKE_WARN_WHEN_RAIN_IS_FILLING_AN_OCCUPIED_PIT_KEEP_THE_FLOOD (his card 2026-11-23: "Keep it, add a warning"):
	/// rain still fills an open pit (physics stays); this red alert names each pawn of ours (colonist, prisoner, slave or
	/// animal) down a pit it will not leave by itself, under open sky (any open square of its pit), while it rains and the
	/// liquid at its square is rising. The decision is RM_PitRoomMath.RainFillAlert / RainRising / RainOurs / RainStays /
	/// PitOpenToSky (selftested); this is its Verse half. The rise is
	/// measured (the liquid at the pawn's square grew since the last look), so a pit a drain or pump keeps level raises nothing.
	/// </summary>
	public class Alert_PitFillingWithRain : Alert_Critical
	{
		private const int RecheckTicks = 250;

		private readonly List<Thing> culprits = new List<Thing>();
		private readonly Dictionary<Pawn, long> lastDl = new Dictionary<Pawn, long>();
		private readonly Dictionary<Pawn, int> riseTick = new Dictionary<Pawn, int>();
		private readonly Dictionary<Pawn, IntVec3> lastAt = new Dictionary<Pawn, IntVec3>();
		private readonly HashSet<Pawn> seen = new HashSet<Pawn>();
		private readonly List<Pawn> gone = new List<Pawn>();
		private int checkedAt = -RecheckTicks;

		public Alert_PitFillingWithRain()
		{
			defaultLabel = "Pit filling with rain";
		}

		private static bool Ours(Pawn p)
		{
			return RM_PitRoomMath.RainOurs(p.Faction == Faction.OfPlayer, p.IsPrisonerOfColony, p.IsSlaveOfColony);
		}

		private List<Thing> Culprits()
		{
			int now = Find.TickManager?.TicksGame ?? 0;
			if (now - checkedAt < RecheckTicks && now >= checkedAt)
			{
				return culprits;
			}
			checkedAt = now;
			culprits.Clear();
			seen.Clear();
			if (RimMandrakeFlowWorksSettings.pitRainFillAlertEnabled && Find.Maps != null)
			{
				foreach (Map map in Find.Maps)
				{
					RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
					if (eng == null)
					{
						continue;
					}
					float rate = map.weatherManager != null ? map.weatherManager.RainRate : 0f;
					bool raining = rate > 0.01f;   // RM_MapComponent_Excavation.RainLevelsNow's own threshold
					int perNotch = RM_PitRoomMath.RainTicksPerNotch(RimMandrakeFlowWorksSettings.PulseIntervalTicks, rate,
						RimMandrakeFlowWorksSettings.rainFillPerPulse);
					foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
					{
						if (!Ours(p) || !eng.IsExcavated(p.Position) || eng.DepthAt(p.Position) == 0)
						{
							continue;
						}
						seen.Add(p);
						long dl = eng.WaterDlAt(p.Position);
						long was;
						IntVec3 at;
						// a rise on the same square only: a pawn stepping onto a deeper square of the pit is not the water rising
						if (lastDl.TryGetValue(p, out was) && dl > was && lastAt.TryGetValue(p, out at) && at == p.Position)
						{
							riseTick[p] = now;
						}
						lastDl[p] = dl;
						lastAt[p] = p.Position;
						int rose;
						int age = riseTick.TryGetValue(p, out rose) ? now - rose : int.MaxValue;
						bool stays = RM_PitRoomMath.RainStays(p.Downed, p.IsPrisonerOfColony, RM_CliffMask.On,
							RM_CliffMask.On && RM_SuperdeepTrap.HasNoWayOut(p), !RM_CliffMask.On && RM_SuperdeepTrap.IsHeld(p));
						bool rising = RM_PitRoomMath.RainRising(age, perNotch, RecheckTicks);
						// the pit's sky, not the pawn's square: walked only when the rest already says alert
						bool openSky = stays && raining && rising && RM_PitRoomMath.PitOpenToSky(p.Position.x, p.Position.z,
							map.Size.x, map.Size.z, (x, z) => { var c = new IntVec3(x, 0, z); return eng.IsExcavated(c) && eng.DepthAt(c) > 0; },
							(x, z) => map.roofGrid.Roofed(new IntVec3(x, 0, z)));
						if (RM_PitRoomMath.RainFillAlert(true, RimMandrakeFlowWorksSettings.rainFillsExcavationsEnabled, true, true,
							stays, !openSky, raining, rising))
						{
							culprits.Add(p);
						}
					}
				}
			}
			gone.Clear();
			foreach (Pawn p in lastDl.Keys)
			{
				if (!seen.Contains(p))
				{
					gone.Add(p);
				}
			}
			foreach (Pawn p in gone)
			{
				lastDl.Remove(p);
				riseTick.Remove(p);
				lastAt.Remove(p);
			}
			return culprits;
		}

		public override TaggedString GetExplanation()
		{
			var sb = new StringBuilder("Rain is filling the pit under these, and they will not get out by themselves:\n");
			foreach (Thing t in culprits)
			{
				sb.Append("\n  - ").Append(t.LabelShortCap);
				RM_MapComponent_Excavation eng = t.Spawned ? RM_SuperdeepTrap.EngineOf(t.Map) : null;
				if (eng != null)
				{
					sb.Append(" (").Append(eng.WaterMetresAt(t.Position).ToString("0.0")).Append(" m of water)");
				}
			}
			sb.Append("\n\nRoof the pit, drain or pump it, or lower a ladder and bring them out before the water is over their heads.");
			return sb.ToString();
		}

		public override AlertReport GetReport()
		{
			return RimMandrakeFlowWorksSettings.pitRainFillAlertEnabled ? AlertReport.CulpritsAre(Culprits()) : AlertReport.Inactive;
		}
	}
}
