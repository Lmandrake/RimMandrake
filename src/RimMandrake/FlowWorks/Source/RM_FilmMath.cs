using System;
using System.Collections.Generic;
using static RimMandrake.FlowWorks.RM_SheetMath;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// FlowWorks 0.2.0 bar canal_film_crops_drink: a filled canal wets the ground it can reach with ONE thin film (owner:
	/// "ALL game wetness should now migrate to a thin film"). The film is the sheet kernel's own water (RM_SheetMath): each
	/// pulse a canal tops the ground it reaches up to <see cref="TargetDl"/> and is debited exactly what the ground took
	/// (soak, evaporation, and what living plants drank: the kernel's Drunk exit). The look and the effect come from one
	/// read of that stock (<see cref="Read"/>): damp, wetter, then standing water only at the kernel's flood tiers.
	///
	/// ⛔ Verse-free: compiled into Source/SelfTest/ as the production file (FilmChecks runs the shipped decision).
	/// </summary>
	public static class RM_FilmMath
	{
		/// <summary>Owner 2026-11-04: "Two squares away from the canal should become "wetted"".</summary>
		public const int FullReachSquares = 2;

		/// <summary>Moderate rain is 2.5-7.6 mm/h (AMS Glossary of Meteorology, "rain"); 4 mm/h at the game's RainRate 1.</summary>
		public const int RainMmPerHourAtRate1 = 4;
		/// <summary>RimWorld: 2,500 ticks per hour (GenDate.TicksPerHour).</summary>
		public const int TicksPerHour = 2500;
		/// <summary>1 mm over one square (2 m²) = 2 L = 20 dL (RM_SheetMath.DlPerCm / 10).</summary>
		public const int DlPerMm = DlPerCm / 10;

		public enum Look : byte { Dry = 0, Damp = 1, Wet = 2, Standing = 3, Ice = 4 }
		public enum Cause : byte { None = 0, Canal = 1, Rain = 2, Spill = 3 }
		public enum Paint : byte { None = 0, Damp = 1, Wet = 2, Sheet = 3, Pool = 4, Ice = 5 }

		/// <summary>A dug cell holding liquid, as the engine reads it this pulse.</summary>
		public struct Canal
		{
			public int Cell;
			public long WaterDl, CapDl;
			public byte Fluid;
		}

		public struct Reached
		{
			public int Cell, Canal, Dist;
		}

		public struct WetResult
		{
			public int Cells;           // ground cells the canals reach this pulse
			public long Wanted;         // dL the film lacked on them
			public long FromCanal, FromRain;
		}

		/// <summary>The film's depth: just below the held moisture (RetentionDl), so the kernel never levels or moves it
		/// (LevelMember needs Dl at or above retention; nothing flows below it), and below SheetDownDl, so it never reaches
		/// a standing tier whatever the retention slider says (0.5-5 cm).</summary>
		public static int TargetDl(Params p) => Math.Max(1, Math.Min(p.RetentionDl, p.SheetDownDl) - 1);

		/// <summary>The tallest dry wall a cut may show and still wet the ground round it: one notch (0.5 m). Water lower
		/// than that does not reach the surface, however much of it the cut holds.</summary>
		public const long MaxDryWallDl = RM_Volume.UnitsPerLevel;

		/// <summary>How far a canal wets: none when empty, frozen, or its water stands more than
		/// <see cref="MaxDryWallDl"/> below the ground; else <see cref="FullReachSquares"/> at half full or more and one
		/// square below that (our own rule: a part-filled canal wets its bank only).</summary>
		public static int ReachFor(long waterDl, long capDl, bool frozen)
		{
			if (frozen || waterDl <= 0 || capDl <= 0 || capDl - waterDl > MaxDryWallDl) return 0;
			return waterDl * 2 >= capDl ? FullReachSquares : 1;
		}

		/// <summary>A canal of <paramref name="fluid"/> at this cell's temperature is frozen (D10's rule).</summary>
		public static bool Frozen(World w, int cell, byte fluid)
		{
			FluidRule fr = w.Fluids[fluid];
			return !fr.NeverFreezes && w.TempDeciC[cell] < fr.FreezeDeciC;
		}

		/// <summary>Ground a film can lie on: it holds sheet and soaks (rock, floors, ice and water never hold a film).</summary>
		public static bool Holds(World w, int cell) => World.HoldsSheet(w.Kinds[cell]) && w.SoakMilliDl[cell] > 0;

		/// <summary>Every ground cell the canals reach, ascending by cell, each with the canal that pays for it: the one with
		/// the most reach left there (ties: the lower canal cell). Steps are 4-neighbour moves over film ground.</summary>
		public static List<Reached> Reach(World w, IList<Canal> canals, byte water)
		{
			var best = new Dictionary<int, Reached>();
			var rem = new Dictionary<int, int>();
			var order = new List<Canal>(canals);
			order.Sort((a, b) => a.Cell.CompareTo(b.Cell));
			var dist = new Dictionary<int, int>();
			var queue = new Queue<int>();
			foreach (Canal k in order)
			{
				if (k.Fluid != water) continue; // only water wets ground into a film (fuel is not drunk)
				int reach = ReachFor(k.WaterDl, k.CapDl, Frozen(w, k.Cell, k.Fluid));
				if (reach <= 0) continue;
				dist.Clear(); queue.Clear();
				dist[k.Cell] = 0; queue.Enqueue(k.Cell);
				while (queue.Count > 0)
				{
					int c = queue.Dequeue(), d = dist[c];
					if (d >= reach) continue;
					for (int dir = 0; dir < 4; dir++)
					{
						int j = Neighbour(w.W, w.H, c, dir);
						if (j < 0 || dist.ContainsKey(j) || !Holds(w, j)) continue;
						dist[j] = d + 1; queue.Enqueue(j);
						int left = reach - (d + 1);
						if (!rem.TryGetValue(j, out int had) || left > had)
						{
							rem[j] = left;
							best[j] = new Reached { Cell = j, Canal = k.Cell, Dist = d + 1 };
						}
					}
				}
			}
			var list = new List<Reached>(best.Values);
			list.Sort((a, b) => a.Cell.CompareTo(b.Cell));
			return list;
		}

		/// <summary>Rain on unroofed film ground, dL per pulse: moderate rain (<see cref="RainMmPerHourAtRate1"/>) times the
		/// game's rain rate, over the pulse's share of an hour.</summary>
		public static int RainDlPerPulse(float rainRate, int pulseTicks)
		{
			if (rainRate <= 0f || pulseTicks <= 0) return 0;
			return (int)Math.Round(rainRate * RainMmPerHourAtRate1 * DlPerMm * pulseTicks / (double)TicksPerHour);
		}

		/// <summary>One pulse of wetting, before the kernel pulse: each reached cell is topped up to <see cref="TargetDl"/>,
		/// rain first (unroofed), then its canal, which is debited first and credited exactly what it gave. A cell holding
		/// another liquid, frozen, or past the wet-cell cap takes nothing.</summary>
		public static WetResult Wet(State s, World w, Params p, IList<Canal> canals, byte water, int rainDlPerPulse,
			Func<int, bool> roofed, Func<int, int, int> debit, Cause[] cause)
		{
			var r = new WetResult();
			int target = TargetDl(p);
			var one = new int[1];
			foreach (Reached x in Reach(w, canals, water))
			{
				int c = x.Cell;
				r.Cells++;
				if (s.Fluid[c] != 0 && s.Fluid[c] != water) continue;
				if (s.Tiers[c] == Tier.Ice) continue;
				int lack = target - s.Dl[c];
				if (lack <= 0) continue;
				r.Wanted += lack;
				one[0] = c;
				if (rainDlPerPulse > 0 && (roofed == null || !roofed(c)))
				{
					int rain = Math.Min(lack, rainDlPerPulse);
					int took = ResolveSpills(s, w, p, new[] { new SpillOffer { LipNearestFirst = one, AmountDl = rain, Fluid = water, From = Source.Rain } })[0];
					r.FromRain += took; lack -= took;
					if (took > 0 && cause != null) cause[c] = Cause.Rain;
				}
				if (lack <= 0) continue;
				var offer = new SpillOffer { LipNearestFirst = one, AmountDl = lack, Fluid = water, From = Source.Canal };
				int can = PreviewSpill(s, w, p, offer);
				if (can <= 0) continue;
				int got = debit == null ? 0 : Math.Max(0, Math.Min(can, debit(x.Canal, can)));
				if (got <= 0) continue;
				offer.AmountDl = got;
				int put = ResolveSpills(s, w, p, new[] { offer })[0];
				r.FromCanal += put;
				if (put > 0 && cause != null) cause[c] = Cause.Canal;
			}
			return r;
		}

		/// <summary>What a living plant drinks per pulse, milli-dL: <paramref name="drinkCmPerDay"/> (a Mod Setting; FAO-56's
		/// typical reference evapotranspiration is about 5 mm/day) times the plant's growth rate (a resting plant drinks
		/// nothing), over the pulses in a day.</summary>
		public static int DrinkMilliDl(float growthRate, float drinkCmPerDay, float pulsesPerDay)
		{
			if (growthRate <= 0f || drinkCmPerDay <= 0f || pulsesPerDay <= 0f) return 0;
			return (int)Math.Round(drinkCmPerDay * DlPerCm * 1000.0 * growthRate / pulsesPerDay);
		}

		/// <summary>The look from the depth and the kernel's tier: damp up to the held moisture, wetter above it, standing
		/// water only at the flood tiers (Sheet from SheetUpDl), ice when frozen.</summary>
		public static Look LookOf(Tier tier, int dl, int retentionDl)
		{
			if (tier == Tier.Ice) return Look.Ice;
			if (tier == Tier.Sheet || tier == Tier.Pool) return Look.Standing;
			if (dl <= 0) return Look.Dry;
			return dl <= retentionDl ? Look.Damp : Look.Wet;
		}

		/// <summary>What the drawer paints: damp shows as darkened ground only on ground that soaks (spec §4).</summary>
		public static Paint PaintOf(Tier tier, int dl, int retentionDl, bool soaks)
		{
			switch (LookOf(tier, dl, retentionDl))
			{
				case Look.Ice: return Paint.Ice;
				case Look.Standing: return tier == Tier.Pool ? Paint.Pool : Paint.Sheet;
				case Look.Wet: return Paint.Wet;
				case Look.Damp: return soaks ? Paint.Damp : Paint.None;
				default: return Paint.None;
			}
		}

		/// <summary>One stock read: the look, the paint and the plant draw all come from the same cell state.</summary>
		public struct CellRead
		{
			public int Dl;
			public byte Fluid;
			public Tier Tier;
			public Look Look;
			public Paint Paint;
			public Cause Cause;
			public int DrinkMilliDl; // 0 when the plant cannot drink here (no plant, another liquid, ice, dry)
		}

		public static CellRead Read(State s, World w, Params p, int cell, Cause[] cause) =>
			Read(s, cell, cause, s.Tiers[cell], p.RetentionDl, w.SoakMilliDl[cell] > 0, w.DrinkFluid, w.DrinkMilliDl[cell]);

		public static CellRead Read(State s, int cell, Cause[] cause, Tier tier, int retentionDl, bool soaks,
			byte drinkFluid, int drinkMilliDl)
		{
			var r = new CellRead { Dl = s.Dl[cell], Fluid = s.Fluid[cell], Tier = tier };
			r.Look = LookOf(r.Tier, r.Dl, retentionDl);
			r.Paint = PaintOf(r.Tier, r.Dl, retentionDl, soaks);
			r.Cause = r.Dl > 0 && cause != null ? cause[cell] : Cause.None;
			if (r.Cause != Cause.None && s.Dried.Exists(d => d.cell == cell)) r.Cause = Cause.None; // dried since the last pulse: not the canal's water now
			if (r.Dl > 0 && r.Cause == Cause.None) r.Cause = Cause.Spill;
			bool drinks = r.Dl > 0 && drinkFluid != 0 && r.Fluid == drinkFluid && r.Tier != Tier.Ice;
			r.DrinkMilliDl = drinks ? drinkMilliDl : 0;
			return r;
		}

		/// <summary>The inspect line: wetness, its source and the plant draw.</summary>
		public static string Inspect(CellRead r, string fluidLabel, float pulsesPerDay) => Inspect(r, fluidLabel, pulsesPerDay, true);

		/// <summary>The same; <paramref name="dampens"/> false (RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: oil, a fuel)
		/// names the thinnest look a film, never damp ground.</summary>
		public static string Inspect(CellRead r, string fluidLabel, float pulsesPerDay, bool dampens)
		{
			if (r.Look == Look.Dry) return null;
			string wet = r.Look == Look.Damp ? (dampens ? "Damp ground" : "Thin film") : r.Look == Look.Wet ? "Wet ground"
				: r.Look == Look.Standing ? "Standing " + fluidLabel : "Frozen " + fluidLabel;
			string src = r.Cause == Cause.Canal ? "from a canal" : r.Cause == Cause.Rain ? "from rain" : "spilled";
			string line = wet + ": " + (r.Dl / (float)DlPerCm).ToString("0.0#") + " cm " + fluidLabel + " " + src;
			if (r.DrinkMilliDl > 0)
				line += "; plants drink " + (r.DrinkMilliDl * pulsesPerDay / 1000f / DlPerCm).ToString("0.0#") + " cm/day";
			return line;
		}
		/// <summary>A cell that dried forgets what wetted it, so water that later reaches it reads as its own source. Clears
		/// every dry cell, every cell dried since the last pulse report (<see cref="State.Dried"/>, kept until a pulse flushes
		/// it) and every cell the report says dried (a cell can dry and be wetted again inside one pulse). Call after the
		/// pulse and before a dry map flushes its dried cells.</summary>
		public static void Forget(State s, PulseReport rep, Cause[] cause)
		{
			if (cause == null) return;
			int n = Math.Min(cause.Length, s.Dl.Length);
			for (int c = 0; c < n; c++)
				if (cause[c] != Cause.None && s.Dl[c] <= 0) cause[c] = Cause.None;
			foreach (var (c, _) in s.Dried)
				if (c < n) cause[c] = Cause.None;
			if (rep != null)
				foreach (var (c, _, to) in rep.TierChanged)
					if (to == Tier.None && c < n) cause[c] = Cause.None;
		}

		/// <summary>The saved record of the sources: version 1, then (cell, cause) for each wet cell with a source. Null when
		/// there is none (nothing is written).</summary>
		public static byte[] CauseSave(State s, Cause[] cause)
		{
			if (cause == null) return null;
			HashSet<int> dried = null;
			if (s.Dried.Count > 0)
			{
				dried = new HashSet<int>();
				foreach (var (cell, _) in s.Dried) dried.Add(cell);
			}
			var keep = new List<int>();
			int n = Math.Min(cause.Length, s.Dl.Length);
			for (int c = 0; c < n; c++)
				if (cause[c] != Cause.None && s.Dl[c] > 0 && !(dried?.Contains(c) ?? false)) keep.Add(c);
			if (keep.Count == 0) return null;
			using (var ms = new System.IO.MemoryStream())
			using (var bw = new System.IO.BinaryWriter(ms))
			{
				bw.Write(1); bw.Write(keep.Count);
				foreach (int c in keep) { bw.Write(c); bw.Write((byte)cause[c]); }
				bw.Flush();
				return ms.ToArray();
			}
		}

		/// <summary>The sources back from <see cref="CauseSave"/> for the loaded state. No record (a save from before the
		/// film) or a damaged one gives no source anywhere (wet cells read "spilled"); a dry cell or an unknown value is
		/// dropped.</summary>
		public static Cause[] CauseLoad(byte[] data, State s)
		{
			int n = s.Dl.Length;
			var r = new Cause[n];
			if (data == null) return r;
			try
			{
				using (var br = new System.IO.BinaryReader(new System.IO.MemoryStream(data)))
				{
					if (br.ReadInt32() != 1) return r;
					int count = br.ReadInt32();
					if (count < 0 || count > n) return new Cause[n];
					for (int i = 0; i < count; i++)
					{
						int c = br.ReadInt32(); byte k = br.ReadByte();
						if (c >= 0 && c < n && k >= (byte)Cause.Canal && k <= (byte)Cause.Spill && s.Dl[c] > 0) r[c] = (Cause)k;
					}
				}
			}
			catch (System.IO.EndOfStreamException)
			{
				return new Cause[n];
			}
			return r;
		}

		/// <summary>The cells whose paint changed since they were last drawn. A tier change is not the only change the
		/// drawer shows: damp and wetter ground are both the Film tier, and the paint also moves with the depth inside it.
		/// <paramref name="painted"/> holds the last drawn paint per cell, <paramref name="shown"/> the cells drawn as not
		/// dry; <paramref name="dirty"/> gets every cell to redraw.</summary>
		public static void Repaint(State s, World w, Params p, byte[] painted, List<int> shown, List<int> dirty)
		{
			dirty.Clear();
			for (int i = shown.Count - 1; i >= 0; i--)
			{
				int c = shown[i];
				byte now = (byte)PaintOf(s.Tiers[c], s.Dl[c], p.RetentionDl, w.SoakMilliDl[c] > 0);
				if (now != painted[c]) { painted[c] = now; dirty.Add(c); }
				if (now == (byte)Paint.None) { shown[i] = shown[shown.Count - 1]; shown.RemoveAt(shown.Count - 1); }
			}
			foreach (int c in s.Occ)
			{
				byte now = (byte)PaintOf(s.Tiers[c], s.Dl[c], p.RetentionDl, w.SoakMilliDl[c] > 0);
				if (now == painted[c]) continue;
				if (painted[c] == (byte)Paint.None) shown.Add(c);
				painted[c] = now; dirty.Add(c);
			}
		}
	}
}
