using System;
using System.Collections.Generic;
using System.IO;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED, Stage 0: the OFFLINE sheet-water kernel
	/// (design/RimMandrake/canal_overflow_flooding_2026-10-21.md §3 Option C as amended by §6, owner answers §5).
	///
	/// A volume-carrying sheet of liquid standing ABOVE ground on undug cells, in whole decilitres. Pulsed (pillar 2,
	/// owner: engine-pulse movement is fine), integer, snapshot fluxes, cell-index order, no Rand. Nothing here is wired
	/// to the game yet: Stage 1 hangs it off RM_MapComponent_Excavation's pulse and feeds it the per-cell topology.
	///
	/// The ledger closes to the dL:
	///   In(all sources) == Standing + Returned + JoinedLake + Soaked + Evaporated + Burned + Purged
	/// Returned (into a dug cell / pit / limited lake with room) is an internal transfer the engine credits; the others
	/// are the disclosed exits (D6). Nothing is ever clamped away: a refused offer or flux stays where it was.
	///
	/// Owner rulings carried as data here: D2 sources (pump, rain, flood, fill-in, gravity feed); D3 crop timer (a crop
	/// under standing overflow dies after <see cref="Params.CropKillPulses"/>, i.e. 1 week; before that it irrigates,
	/// reported per cell); D4 doors leak slowly (edge conductance <see cref="Params.DoorLeakPermille"/>); D8 sheets lie
	/// level (each connected saturated puddle is levelled exactly every pulse, <see cref="Params.LevelBasins"/>; the
	/// diffusion sweeps only spread it to new ground); D9 retention and micro-relief are physical (they decide where a
	/// spill stops and where puddles linger); D10 a sheet below its fluid's freezing point turns to its own ice tier,
	/// keeping every dL, and thaws back; lowering the sheet cap stops further filling and deletes nothing.
	///
	/// ⛔ Verse-free: compiled into Source/SelfTest/ as the production file.
	/// </summary>
	public static class RM_SheetMath
	{
		public const int KernelVersion = 3; // 2: D8 levelling, D10 ice tier (no v1 saves exist); 3: canal film (Source.Canal, Drunk exit, DrinkRem). Load reads 2 and 3

		/// <summary>1 cm of liquid over one square (2 m²) = 20 L = 200 dL.</summary>
		public const int DlPerCm = RM_Volume.UnitsPerLevel / RM_Volume.CentimetresPerNotch;

		/// <summary>One RimWorld week at the default 250-tick pulse: 7 × 60,000 / 250.</summary>
		public static int PulsesFor(int ticks, int pulseIntervalTicks) =>
			pulseIntervalTicks <= 0 ? 0 : (ticks + pulseIntervalTicks - 1) / pulseIntervalTicks;

		public const int TicksPerWeek = 7 * 60000;

		/// <summary>RIMMANDRAKE_FIX_FLOWWORKS_CROP_WEEK_FOLLOWS_PULSE_SLIDER (blind cycle 2): the crop-drown delay is stored as pulses
		/// at this shipped pulse length (RM_SheetSettings.cropDrownPulses, 1680 = one week); the kernel counts pulses of the
		/// CURRENT flow pulse, which is its own Mod Setting (60-2500 ticks). Unconverted, that slider made the week 1.7 to 70 days.</summary>
		public const int CropDelayBasePulseTicks = 250;

		/// <summary>The kernel's <see cref="Params.CropKillPulses"/> for a delay stored as <paramref name="pulsesAtBase"/> pulses of
		/// <see cref="CropDelayBasePulseTicks"/>, at a flow pulse of <paramref name="pulseIntervalTicks"/>: the same time, rounded up
		/// to whole pulses, never below one.</summary>
		public static int CropKillPulsesFor(int pulsesAtBase, int pulseIntervalTicks) =>
			Math.Max(1, PulsesFor((int)Math.Min(int.MaxValue, (long)Math.Max(1, pulsesAtBase) * CropDelayBasePulseTicks), pulseIntervalTicks));

		/// <summary>What a cell is to the sheet. The engine maps the map onto these (Stage 1); the kernel never reads Verse.</summary>
		public enum Kind : byte
		{
			Open = 0,      // undug, open ground: may hold sheet
			Blocked = 1,   // wall, edifice, foundation, closed sluice, map edge
			Door = 2,      // holds sheet; every edge touching it passes DoorLeakPermille of the normal flux (D4)
			Grate = 3,     // FlowWorks grate/open sluice/flow door: passes like open ground
			Receiver = 4,  // dug cell, pit, SUPERDEEP or LIMITED lake: takes mobile water up to its room (internal transfer)
			Sink = 5,      // limitless natural water: takes all mobile water, disclosed as "joined the lake"
		}

		/// <summary>Canal (0.2.0 canal_film_crops_drink): a filled canal topping up the thin film on the ground it reaches; the
		/// engine debits the canal exactly what it credits (RM_FilmMath.TopUp).</summary>
		public enum Source : byte { Pump = 0, Rain = 1, Flood = 2, FillIn = 3, Gravity = 4, Canal = 5 }
		public const int SourceCount = 6;
		private const int SourceCountV2 = 5; // a version-2 save holds the five sources before Canal

		/// <summary>Ice (D10) is its own tier: the same dL, frozen in place. It is drawn as ice, neither flows, returns nor
		/// soaks, and pauses the D3 crop timer; it thaws back to the depth tier its dL calls for.</summary>
		public enum Tier : byte { None = 0, Film = 1, Sheet = 2, Pool = 3, Ice = 4 }

		/// <summary>Per-fluid behaviour (index = fluid id; 0 is "none" and never used).</summary>
		public struct FluidRule
		{
			public int InfiltrationPermille; // × the cell's soak rate
			public int EvaporationPermille;  // × the cell's evaporation rate
			public int FreezeDeciC;          // D10: freezes strictly below this (tenths of °C, from the quantised reading); water 0
			public bool NeverFreezes;        // fuels and the like
			public int BoilMilliDl;          // a liquid that boils at ambient (propane): loses at least this per pulse, roof or not
			public int BoilAboveDeciC;       // ...while the cell is warmer than its boiling point (tenths of °C)
		}

		public sealed class Params
		{
			public int SweepsPerPulse = 3;
			public int RetentionDl = DlPerCm;            // held moisture: below this nothing flows (§6 item 6)
			public int MinReceiveDl = DlPerCm / 2;        // q_min: a dry cell is never wetted by less (§6 item 6)
			public int SheetCapDl = 50 * DlPerCm;         // 0.5 m
			public int MaxWetCells = 4000;
			public int MaxDonorsPerSweep = int.MaxValue;  // the work cap, separate from the wet cap (§6 item 5)
			public int ReliefDl = DlPerCm;                // micro-relief amplitude ±1 cm (D9: physical)
			public bool LevelBasins = true;               // D8: sheets lie level (false = the diffusion kernel alone, for tests)
			public int ThawMarginDeciC = 10;              // D10: ice thaws only 1 °C above the freezing point (no flapping)
			public int DoorLeakPermille = 50;             // D4: a door edge passes 5% of the normal flux
			public int SheetUpDl = 3 * DlPerCm, SheetDownDl = 2 * DlPerCm;
			public int PoolUpDl = 15 * DlPerCm, PoolDownDl = 13 * DlPerCm;
			public int CropKillPulses = PulsesFor(TicksPerWeek, 250); // D3: 1 week of standing overflow
			public Tier CropStandMinTier = Tier.Sheet;    // "standing overflow"; a film only irrigates
			public int SleepAfterPulses = 4;
		}

		public struct SpillOffer
		{
			public int[] LipNearestFirst; // cells nearest the inflow first (§6 item 8); the engine walks the body outward
			public int AmountDl;
			public byte Fluid;
			public Source From;
		}

		/// <summary>Disclosed per-pulse effects for the engine to apply (Stage 2): irrigation and crop deaths.</summary>
		public sealed class PulseReport
		{
			/// <summary>D3: what soaked in this pulse, per cell, WITH the liquid that soaked (FA_core_sim_4.3): a square a
			/// non-water liquid spread onto during this same pulse is told apart from water without a pre-pulse snapshot.</summary>
			public readonly List<(int cell, int dl, byte fluid)> Soaked = new List<(int, int, byte)>();
			/// <summary>D3: cells whose standing-overflow counter is at CropKillPulses or past it, reported EVERY pulse
			/// with the counter (saturated). The engine kills a crop there only once ITS OWN exposure,
			/// <see cref="CropDrowns"/>, reaches the delay: a crop replanted under a standing sheet still gets its full
			/// exposure, and one planted just before the cell crossed is not killed early (FA_core_sim_4.4).</summary>
			public readonly List<(int cell, int stand)> CropDrowning = new List<(int, int)>();
			public readonly List<(int cell, Tier from, Tier to)> TierChanged = new List<(int, Tier, Tier)>();
			public readonly List<(int cell, int dl)> Returned = new List<(int, int)>(); // credit these through the engine
			/// <summary>canal_film_crops_drink: what living plants drank this pulse, per cell (water only).</summary>
			public readonly List<(int cell, int dl)> Drunk = new List<(int, int)>();
			public void Clear() { Soaked.Clear(); CropDrowning.Clear(); TierChanged.Clear(); Returned.Clear(); Drunk.Clear(); }
		}

		/// <summary>The map's topology and rates as the engine sees it this pulse. NOT persisted by the kernel: the
		/// engine rebuilds it from authoritative state (§6 item 7).</summary>
		public sealed class World
		{
			public readonly int W, H;
			public readonly Kind[] Kinds;
			public readonly int[] RoomDl;          // Receiver: room left; Sink ignores it
			public readonly byte[] BodyFluid;      // Receiver/Sink: the body's fluid (0 = empty, takes any)
			public readonly int[] SoakMilliDl;     // per pulse, by base-terrain class (0 on rock, floors, ice, mud, water)
			public readonly int[] EvapMilliDl;     // per pulse, by temperature and roof (0 at or below 0 °C)
			public readonly int[] TempDeciC;       // D10: outdoor/room temperature in tenths of °C (default 20 °C)
			/// <summary>canal_film_crops_drink: what a living plant on the cell drinks per pulse, milli-dL (0 = no plant); only
			/// <see cref="DrinkFluid"/> is drunk, never on ice.</summary>
			public readonly int[] DrinkMilliDl;
			public byte DrinkFluid;               // the fluid plants drink (water); 0 = none
			public FluidRule[] Fluids = new FluidRule[256];

			/// <summary>Stage 1 (§6 item 1): the engine's atomic credit for a Receiver: (cell, wanted dL, fluid) → dL it actually
			/// took (0..wanted). Null offline: <see cref="RoomDl"/> alone decides. The sheet debits exactly what it returns.</summary>
			public Func<int, int, byte, int> Credit;

			public World(int w, int h)
			{
				W = w; H = h;
				int n = w * h;
				Kinds = new Kind[n]; RoomDl = new int[n]; BodyFluid = new byte[n];
				SoakMilliDl = new int[n]; EvapMilliDl = new int[n]; TempDeciC = new int[n]; DrinkMilliDl = new int[n];
				for (int c = 0; c < n; c++) TempDeciC[c] = 200;
				for (int f = 1; f < 256; f++) Fluids[f] = new FluidRule { InfiltrationPermille = 1000, EvaporationPermille = 1000 };
			}

			public World Clone()
			{
				var c = new World(W, H);
				Array.Copy(Kinds, c.Kinds, Kinds.Length); Array.Copy(RoomDl, c.RoomDl, RoomDl.Length);
				Array.Copy(BodyFluid, c.BodyFluid, BodyFluid.Length);
				Array.Copy(SoakMilliDl, c.SoakMilliDl, SoakMilliDl.Length); Array.Copy(EvapMilliDl, c.EvapMilliDl, EvapMilliDl.Length);
				Array.Copy(TempDeciC, c.TempDeciC, TempDeciC.Length); Array.Copy(DrinkMilliDl, c.DrinkMilliDl, DrinkMilliDl.Length);
				c.DrinkFluid = DrinkFluid;
				c.Fluids = (FluidRule[])Fluids.Clone();
				c.Credit = Credit;
				return c;
			}

			public static bool HoldsSheet(Kind k) => k == Kind.Open || k == Kind.Door || k == Kind.Grate;
		}

		/// <summary>Everything a continuation needs (§6 item 4). Save/Load round-trips it exactly.</summary>
		public sealed class State
		{
			public readonly int W, H;
			public int[] Dl;            // sheet water per cell
			public byte[] Fluid;        // 0 = dry
			public int[] SoakRem, EvapRem, DrinkRem; // milli-dL remainders
			public Tier[] Tiers;        // hysteresis state
			public int[] Stand;         // D3: consecutive pulses at CropStandMinTier or above (saturates at kill+1)
			public byte[] Calm;         // pulses without incident flux; >= SleepAfterPulses = asleep (skips flow only)
			public uint Salt;
			public long Pulse;
			public readonly long[] In = new long[SourceCount];
			public long Returned, JoinedLake, Soaked, Evaporated, Burned, Purged;
			public long Drunk; // canal_film_crops_drink: drunk by living plants (an exit, like Soaked)
			internal readonly List<int> Occ = new List<int>(); // wet cells, ascending; rebuilt on load
			internal readonly List<(int cell, Tier was)> Dried = new List<(int, Tier)>(); // reported by the next pulse; not saved (a dry cell has no picture to keep)
			internal readonly Scratch Work = new Scratch(); // per-pulse working memory, reused (never saved, never part of the state)

			public State(int w, int h, uint salt)
			{
				W = w; H = h; Salt = salt;
				int n = w * h;
				Dl = new int[n]; Fluid = new byte[n]; SoakRem = new int[n]; EvapRem = new int[n]; DrinkRem = new int[n];
				Tiers = new Tier[n]; Stand = new int[n]; Calm = new byte[n];
			}

			public long TotalIn { get { long s = 0; for (int i = 0; i < SourceCount; i++) s += In[i]; return s; } }
			public long Standing { get { long s = 0; foreach (int c in Occ) s += Dl[c]; return s; } }
			public long TotalOut => Returned + JoinedLake + Soaked + Evaporated + Burned + Purged + Drunk;
			public int WetCount => Occ.Count;
			public bool LedgerCloses => TotalIn == Standing + TotalOut;
		}

		/// <summary>FlowWorks GPT review 2026-10-22: the pulse's working memory, allocated once per state and reused, so a pulse
		/// allocates nothing in steady state and never scans the whole map (touched cells are a list, seen cells a stamp).</summary>
		internal sealed class Scratch
		{
			public bool[] TouchMark;
			public readonly List<int> TouchList = new List<int>();
			public int[] SeenStamp;
			public int SeenGen;
			public readonly List<int> Comp = new List<int>();
			public readonly Stack<int> Stack = new Stack<int>();
			public readonly List<Flux> Props = new List<Flux>();
			public readonly List<Flux> Acc = new List<Flux>();
			public readonly Dictionary<int, byte> Winner = new Dictionary<int, byte>();
			public readonly Dictionary<int, int> Reserved = new Dictionary<int, int>();
			public readonly Dictionary<int, int> Credit = new Dictionary<int, int>();
			public readonly List<int> Keys = new List<int>();
			public readonly int[] F4 = new int[4], Nb4 = new int[4], Want = new int[4];

			public void Ensure(int n)
			{
				if (TouchMark == null || TouchMark.Length != n) { TouchMark = new bool[n]; SeenStamp = new int[n]; SeenGen = 0; TouchList.Clear(); }
			}

			public int NextSeenGen()
			{
				if (++SeenGen == int.MaxValue) { Array.Clear(SeenStamp, 0, SeenStamp.Length); SeenGen = 1; }
				return SeenGen;
			}
		}

		private static void Touch(State s, int c)
		{
			Scratch k = s.Work;
			if (k.TouchMark[c]) return;
			k.TouchMark[c] = true; k.TouchList.Add(c);
		}

		// ── relief (§3 step 2, §6 item 13): a fixed integer hash with a persisted salt ──

		public static int Relief(uint salt, int cell, int amplitude)
		{
			if (amplitude <= 0) return 0;
			uint x = (uint)cell * 0x9E3779B1u ^ salt;
			x ^= x >> 16; x *= 0x7FEB352Du; x ^= x >> 15; x *= 0x846CA68Bu; x ^= x >> 16;
			return (int)(x % (uint)(2 * amplitude + 1)) - amplitude;
		}

		private static readonly int[] DX = { 0, 1, 0, -1 }; // N, E, S, W in RimWorld's (x, z): index = z * W + x
		private static readonly int[] DZ = { 1, 0, -1, 0 };

		public static int Neighbour(int w, int h, int cell, int d)
		{
			int x = cell % w + DX[d], z = cell / w + DZ[d];
			return x < 0 || z < 0 || x >= w || z >= h ? -1 : z * w + x;
		}

		private static bool Compatible(byte a, byte b) => a == 0 || b == 0 || a == b;

		// ── spill (§3 step 1, §6 items 1/8): offer → accepted dL; the caller debits exactly that ──

		/// <summary>Resolves every offer of this pulse at once, in a stable order that does not depend on the order the
		/// caller collected them in (fluid, then first lip cell, then source, then amount, then the lip list). Each offer
		/// fills its lips nearest-first up to the sheet cap; a dry lip is taken only under the wet-cell cap, and never by
		/// a different fluid. Returns the dL accepted per offer, in the caller's order. The rest is refused back to the
		/// inflow (back-pressure), never destroyed.</summary>
		public static int[] ResolveSpills(State s, World w, Params p, IList<SpillOffer> offers)
		{
			var order = new int[offers.Count];
			for (int i = 0; i < order.Length; i++) order[i] = i;
			Array.Sort(order, (a, b) => CompareOffers(offers[a], offers[b]));
			var accepted = new int[offers.Count];
			bool added = false;
			foreach (int oi in order)
			{
				SpillOffer o = offers[oi];
				if (o.AmountDl <= 0 || o.Fluid == 0 || o.LipNearestFirst == null) continue;
				int left = o.AmountDl;
				foreach (int c in o.LipNearestFirst)
				{
					if (left == 0) break;
					if (c < 0 || c >= s.Dl.Length || !World.HoldsSheet(w.Kinds[c])) continue;
					if (!Compatible(s.Fluid[c], o.Fluid)) continue;
					if (s.Tiers[c] == Tier.Ice) continue; // D10: an iced lip takes no new spill; the next lip is tried
					if (s.Dl[c] == 0 && s.Occ.Count >= p.MaxWetCells) continue;
					int room = p.SheetCapDl - s.Dl[c];
					if (room <= 0) continue;
					int take = Math.Min(room, left);
					if (s.Dl[c] == 0) { s.Occ.Add(c); added = true; }
					s.Dl[c] += take; s.Fluid[c] = o.Fluid;
					left -= take;
					WakeAround(s, w, c);
				}
				accepted[oi] = o.AmountDl - left;
				s.In[(int)o.From] += accepted[oi];
			}
			if (added) s.Occ.Sort();
			return accepted;
		}

		/// <summary>The dL <see cref="ResolveSpills"/> would accept for this one offer right now, changing nothing. A caller
		/// that can only debit in steps (or must check before it removes from a store) asks this first, then offers exactly
		/// what it can debit; the accept is then exact because nothing else runs in between.</summary>
		public static int PreviewSpill(State s, World w, Params p, SpillOffer o)
		{
			if (o.AmountDl <= 0 || o.Fluid == 0 || o.LipNearestFirst == null) return 0;
			int left = o.AmountDl, wet = s.Occ.Count;
			var room = new Dictionary<int, int>();
			foreach (int c in o.LipNearestFirst)
			{
				if (left == 0) break;
				if (c < 0 || c >= s.Dl.Length || !World.HoldsSheet(w.Kinds[c])) continue;
				if (!Compatible(s.Fluid[c], o.Fluid)) continue;
				if (s.Tiers[c] == Tier.Ice) continue;
				bool seen = room.TryGetValue(c, out int r);
				if (!seen) r = p.SheetCapDl - s.Dl[c];
				if (!seen && s.Dl[c] == 0) { if (wet >= p.MaxWetCells) continue; wet++; }
				if (r <= 0) continue;
				int take = Math.Min(r, left);
				room[c] = r - take;
				left -= take;
			}
			return o.AmountDl - left;
		}

		private static int CompareOffers(SpillOffer a, SpillOffer b)
		{
			int r = a.Fluid.CompareTo(b.Fluid); if (r != 0) return r;
			int la = a.LipNearestFirst?.Length ?? 0, lb = b.LipNearestFirst?.Length ?? 0;
			r = (la > 0 ? a.LipNearestFirst[0] : -1).CompareTo(lb > 0 ? b.LipNearestFirst[0] : -1); if (r != 0) return r;
			r = ((int)a.From).CompareTo((int)b.From); if (r != 0) return r;
			r = a.AmountDl.CompareTo(b.AmountDl); if (r != 0) return r;
			r = la.CompareTo(lb); if (r != 0) return r;
			for (int i = 0; i < la; i++) { r = a.LipNearestFirst[i].CompareTo(b.LipNearestFirst[i]); if (r != 0) return r; }
			return 0;
		}

		/// <summary>A topology or neighbour change wakes the cell and its four neighbours (§3 step 6, §6 item 9).</summary>
		public static void WakeAround(State s, World w, int cell)
		{
			s.Calm[cell] = 0;
			for (int d = 0; d < 4; d++) { int n = Neighbour(s.W, s.H, cell, d); if (n >= 0) s.Calm[n] = 0; }
		}

		/// <summary>FLOWWORKS_SHEETS_DIAGNOSE_LOAD_DIVERGES: what the caller last classified each cell as, so a cell whose kind
		/// CHANGED can wake its neighbours (<see cref="WakeAround"/>) and a save/load continues exactly as an uninterrupted run.
		/// The bug it replaces: the component compared against <see cref="World.Kinds"/>, which a loaded game rebuilds fail-closed
		/// (all Blocked), so the first pulse after every load read every wet cell's ring as "changed" and reset its calm counter;
		/// an uninterrupted run did not, and the two trajectories split (live row SAVE_LOAD_CONTINUES_IDENTICAL).
		/// The rule depends only on what is saved: a change counts when the cell was last looked at in this generation or the
		/// one before (one generation = one pulse's refresh, plus the classifications between it and the next). A look older
		/// than that is a first look, never a change (the ring that saw it then is gone; a cell that changes inside the
		/// current ring was seen last pulse and wakes as before). <see cref="Save"/> keeps exactly those two generations.</summary>
		public sealed class KindMemory
		{
			public const int Version = 1;
			private readonly Kind[] last;
			private readonly int[] seen; // generation of the last look; 0 = never
			private int gen = 2;

			public KindMemory(int cells)
			{
				last = new Kind[cells];
				seen = new int[cells];
			}

			public int Cells => seen.Length;

			/// <summary>Start a new generation (the caller's refresh at the head of each pulse).</summary>
			public void NextGeneration()
			{
				if (gen == int.MaxValue - 1)
				{
					// rebase, keeping the two live generations exact (once in 2^31 pulses)
					for (int i = 0; i < seen.Length; i++) seen[i] = seen[i] >= gen - 1 ? seen[i] - (gen - 3) : 0;
					gen = 3;
				}
				gen++;
			}

			/// <summary>Record <paramref name="now"/> for <paramref name="cell"/>; true when it differs from a recent look.</summary>
			public bool Changed(int cell, Kind now)
			{
				bool changed = seen[cell] != 0 && seen[cell] >= gen - 1 && last[cell] != now;
				last[cell] = now;
				seen[cell] = gen;
				return changed;
			}

			/// <summary>The two live generations: (cell, kind, age 0|1), ascending by cell.</summary>
			public byte[] Save()
			{
				using (var ms = new MemoryStream())
				using (var bw = new BinaryWriter(ms))
				{
					int n = 0;
					for (int i = 0; i < seen.Length; i++) if (seen[i] != 0 && seen[i] >= gen - 1) n++;
					bw.Write(Version); bw.Write(seen.Length); bw.Write(n);
					for (int i = 0; i < seen.Length; i++)
					{
						if (seen[i] == 0 || seen[i] < gen - 1) continue;
						bw.Write(i); bw.Write((byte)last[i]); bw.Write((byte)(gen - seen[i]));
					}
					bw.Flush();
					return ms.ToArray();
				}
			}

			/// <summary>A memory of <paramref name="cells"/> cells holding what <see cref="Save"/> wrote. Throws on another
			/// version or map size (the caller then starts empty: every cell's next look is a first look, nothing is lost).</summary>
			public static KindMemory Load(byte[] data, int cells)
			{
				var m = new KindMemory(cells);
				using (var br = new BinaryReader(new MemoryStream(data)))
				{
					int ver = br.ReadInt32();
					if (ver != Version) throw new InvalidDataException("sheet kind memory version " + ver + ", this build reads " + Version);
					int size = br.ReadInt32();
					if (size != cells) throw new InvalidDataException("sheet kind memory is for " + size + " cells, this map has " + cells);
					int n = br.ReadInt32();
					for (int k = 0; k < n; k++)
					{
						int c = br.ReadInt32();
						Kind kind = (Kind)br.ReadByte();
						int age = br.ReadByte();
						if (c < 0 || c >= cells || age > 1) throw new InvalidDataException("sheet kind memory entry out of range");
						m.last[c] = kind;
						m.seen[c] = m.gen - age;
					}
				}
				return m;
			}
		}

		// ── the pulse ──

		internal struct Flux { public int From, To, Dl, MinNew; public byte Fluid; }

		/// <summary>One engine pulse: freeze/thaw (D10), K relax sweeps, basin levelling (D8), return/absorb, losses on every wet cell, tiers, crop timer, sleep.
		/// Spills are resolved before it by <see cref="ResolveSpills"/>.</summary>
		public static void Pulse(State s, World w, Params p, PulseReport rep)
		{
			rep?.Clear();
			// drying that happened BEFORE this pulse (PurgeAll, or anything else between pulses) is reported first, so a
			// consumer replaying TierChanged in order never sees a refilled cell's new tier followed by its old drying
			FlushDried(s, rep);
			if (s.Occ.Count == 0) { s.Pulse++; return; } // a dry map costs nothing
			Scratch k = s.Work;
			k.Ensure(s.Dl.Length);
			Freeze(s, w, p, rep);
			for (int i = 0; i < p.SweepsPerPulse; i++) Sweep(s, w, p);
			if (p.LevelBasins) Level(s, w, p);
			ReturnAndAbsorb(s, w, p, rep);
			Losses(s, w, p, rep);
			Tiers(s, p, rep);
			// sleep counters: every wet cell with no flux this pulse gets calmer; a touched one wakes itself and its
			// neighbours (a neighbour that moved may have opened a gradient)
			foreach (int c in s.Occ)
				if (!k.TouchMark[c]) s.Calm[c] = (byte)Math.Min(255, s.Calm[c] + 1);
			foreach (int c in k.TouchList) { WakeAround(s, w, c); k.TouchMark[c] = false; }
			k.TouchList.Clear();
			s.Pulse++;
		}

		private static void Sweep(State s, World w, Params p)
		{
			int W = s.W, H = s.H;
			Scratch k = s.Work;
			var props = k.Props; props.Clear();
			int[] f4 = k.F4, nb4 = k.Nb4;
			int donors = 0;
			// Phase A: proposals from the snapshot (nothing is applied until phase D, so order cannot matter)
			foreach (int i in s.Occ)
			{
				if (s.Calm[i] >= p.SleepAfterPulses) continue;
				if (!World.HoldsSheet(w.Kinds[i])) continue;
				if (s.Tiers[i] == Tier.Ice) continue;
				int mobile = s.Dl[i] - p.RetentionDl;
				if (mobile <= 0) continue;
				if (donors++ >= p.MaxDonorsPerSweep) break;
				long Hi = (long)s.Dl[i] + Relief(s.Salt, i, p.ReliefDl);
				long sum = 0;
				for (int d = 0; d < 4; d++)
				{
					f4[d] = 0; int j = nb4[d] = Neighbour(W, H, i, d);
					if (j < 0 || !World.HoldsSheet(w.Kinds[j])) continue;
					if (!Compatible(s.Fluid[j], s.Fluid[i])) continue;
					if (s.Tiers[j] == Tier.Ice) continue;
					long Hj = (long)s.Dl[j] + Relief(s.Salt, j, p.ReliefDl);
					long diff = Hi - Hj;
					if (diff < 2) continue;
					long f = diff / 5;
					if (w.Kinds[i] == Kind.Door || w.Kinds[j] == Kind.Door)
					{
						if (p.DoorLeakPermille <= 0) continue;   // GPT deep review 2026-10-22 #10: the 0% setting seals a door
						f = f * p.DoorLeakPermille / 1000;
					}
					if (f < 1) f = 1; // no dead zone (§6 item 13): f ≤ diff/2 always, so no overshoot
					// SHEET_LEVEL_FIX_DRY_ISLAND_UNDER_POOL (blind cycle 1): a dry square whose ground sits well under the donor's
					// surface (diff/2 at least the dry-square minimum) is wetted with that minimum; diff/5 alone left a square 0.6 cm
					// up inside a 3 cm pool dry for good. Still no overshoot: f ≤ diff/2.
					int minNewHere = w.Kinds[i] == Kind.Door || w.Kinds[j] == Kind.Door ? 1 : p.MinReceiveDl;
					if (s.Dl[j] == 0 && f < minNewHere && diff / 2 >= minNewHere) f = minNewHere;
					f4[d] = (int)Math.Min(f, int.MaxValue);
					sum += f4[d];
				}
				if (sum == 0) continue;
				if (sum > mobile)
				{
					// virtual-pipes outflow limit in integers; the remainder 1 dL each in N,E,S,W order
					long given = 0; int[] want = k.Want; Array.Copy(f4, want, 4);
					for (int d = 0; d < 4; d++) { f4[d] = (int)(want[d] * (long)mobile / sum); given += f4[d]; }
					for (int d = 0; d < 4 && given < mobile; d++) if (f4[d] < want[d]) { f4[d]++; given++; }
				}
				for (int d = 0; d < 4; d++)
				{
					if (f4[d] <= 0) continue;
					int j = nb4[d];
					// never dust-thin new cells; except under a door, whose leak is slow by design (D4) and would
					// otherwise never wet the door cell at all
					int minNew = w.Kinds[i] == Kind.Door || w.Kinds[j] == Kind.Door ? 1 : p.MinReceiveDl;
					if (s.Dl[j] == 0 && f4[d] < minNew) continue;
					props.Add(new Flux { From = i, To = j, Dl = f4[d], MinNew = minNew, Fluid = s.Fluid[i] });
				}
			}
			if (props.Count == 0) return;
			// Phase B: fluid arbitration on dry receivers: the lowest fluid id wins; the loser stays upstream
			var winner = k.Winner; winner.Clear();
			foreach (var fx in props)
				if (s.Dl[fx.To] == 0 && (!winner.TryGetValue(fx.To, out byte b) || fx.Fluid < b)) winner[fx.To] = fx.Fluid;
			// Phase C: receiver room and the wet-cell cap resolved before commit, in donor-index then N,E,S,W order
			var reserved = k.Reserved; reserved.Clear();
			int wet = s.Occ.Count;
			var acc = k.Acc; acc.Clear();
			foreach (var fx0 in props)
			{
				Flux fx = fx0;
				int j = fx.To;
				if (s.Dl[j] == 0 && winner[j] != fx.Fluid) continue;
				reserved.TryGetValue(j, out int r);
				bool dryNew = s.Dl[j] == 0 && r == 0;
				if (dryNew && wet >= p.MaxWetCells) continue;
				int room = p.SheetCapDl - s.Dl[j] - r;
				if (room <= 0) continue;
				if (fx.Dl > room) fx.Dl = room;
				if (dryNew && fx.Dl < fx.MinNew) continue;
				reserved[j] = r + fx.Dl;
				if (dryNew) wet++;
				acc.Add(fx);
			}
			// Phase D: commit
			bool added = false;
			foreach (var fx in acc)
			{
				s.Dl[fx.From] -= fx.Dl;
				if (s.Dl[fx.To] == 0) { s.Occ.Add(fx.To); added = true; }
				s.Dl[fx.To] += fx.Dl; s.Fluid[fx.To] = fx.Fluid;
				Touch(s, fx.From); Touch(s, fx.To);
				WakeAround(s, w, fx.To);
			}
			Compact(s, added);
		}

		/// <summary>§3 step 3 / §6 item 1: mobile water beside a Receiver with room drains into it (internal transfer,
		/// reported for the engine to credit); beside a Sink it joins the lake (disclosed). A full or foreign-fluid
		/// receiver refuses. A DOOR cell drains through each edge at most DoorLeakPermille of its mobile water (at least 1 dL)
		/// per pulse, the same slow leak as its sweeps (D4; FlowWorks GPT review 2026-10-22: it used to drain at full rate).</summary>
		private static void ReturnAndAbsorb(State s, World w, Params p, PulseReport rep)
		{
			Scratch k = s.Work;
			var credit = k.Credit; credit.Clear();
			foreach (int i in s.Occ)
			{
				if (!World.HoldsSheet(w.Kinds[i])) continue;
				if (s.Tiers[i] == Tier.Ice) continue;
				if (w.Kinds[i] == Kind.Door && p.DoorLeakPermille <= 0) continue;   // GPT deep review 2026-10-22 #10
				int mobile = s.Dl[i] - p.RetentionDl;
				int edgeCap = w.Kinds[i] == Kind.Door && mobile > 0
					? (int)Math.Max(1L, (long)mobile * p.DoorLeakPermille / 1000) : int.MaxValue;
				for (int d = 0; d < 4 && mobile > 0; d++)
				{
					int j = Neighbour(s.W, s.H, i, d);
					if (j < 0) continue;
					Kind kj = w.Kinds[j];
					if (kj != Kind.Receiver && kj != Kind.Sink) continue;
					if (!Compatible(w.BodyFluid[j], s.Fluid[i])) continue;
					int give;
					if (kj == Kind.Sink) { give = Math.Min(mobile, edgeCap); s.JoinedLake += give; }
					else
					{
						give = Math.Min(Math.Min(mobile, edgeCap), w.RoomDl[j]);
						if (give <= 0) continue;
						if (w.Credit != null)
						{
							give = Math.Max(0, Math.Min(give, w.Credit(j, give, s.Fluid[i])));
							if (give <= 0) continue;
						}
						w.RoomDl[j] -= give; s.Returned += give;
						if (w.BodyFluid[j] == 0) w.BodyFluid[j] = s.Fluid[i];
						credit.TryGetValue(j, out int c0); credit[j] = c0 + give;
					}
					s.Dl[i] -= give; mobile -= give; Touch(s, i);
				}
			}
			if (rep != null && credit.Count > 0)
			{
				var keys = k.Keys; keys.Clear(); keys.AddRange(credit.Keys); keys.Sort();
				foreach (int key in keys) rep.Returned.Add((key, credit[key]));
			}
			Compact(s, false);
		}

		/// <summary>§3 step 4, §6 item 3: losses run on EVERY wet cell every pulse (asleep or not), integer dL with the
		/// remainder carried. Soak is reported per cell: it is the irrigation (D3).</summary>
		private static void Losses(State s, World w, Params p, PulseReport rep)
		{
			foreach (int c in s.Occ)
			{
				FluidRule fr = w.Fluids[s.Fluid[c]];
				long soakRate = s.Tiers[c] == Tier.Ice ? 0 : (long)w.SoakMilliDl[c] * fr.InfiltrationPermille / 1000; // frozen: no soak
				long evapRate = (long)w.EvapMilliDl[c] * fr.EvaporationPermille / 1000;
				if (fr.BoilMilliDl > 0 && w.TempDeciC[c] > fr.BoilAboveDeciC) evapRate = Math.Max(evapRate, fr.BoilMilliDl); // fuel_spill_research.md
				if (soakRate > 0)
				{
					long acc = s.SoakRem[c] + soakRate;
					int take = (int)Math.Min(acc / 1000, s.Dl[c]);
					s.SoakRem[c] = (int)(acc % 1000);
					if (take > 0) { s.Dl[c] -= take; s.Soaked += take; rep?.Soaked.Add((c, take, s.Fluid[c])); }
				}
				// canal_film_crops_drink: a living plant drinks its cell's water (film or standing), never ice or another liquid
				long drinkRate = w.DrinkFluid != 0 && s.Fluid[c] == w.DrinkFluid && s.Tiers[c] != Tier.Ice ? w.DrinkMilliDl[c] : 0;
				if (drinkRate > 0)
				{
					long acc = s.DrinkRem[c] + drinkRate;
					int take = (int)Math.Min(acc / 1000, s.Dl[c]);
					s.DrinkRem[c] = (int)(acc % 1000);
					if (take > 0) { s.Dl[c] -= take; s.Drunk += take; rep?.Drunk.Add((c, take)); }
				}
				if (evapRate > 0)
				{
					long acc = s.EvapRem[c] + evapRate;
					int take = (int)Math.Min(acc / 1000, s.Dl[c]);
					s.EvapRem[c] = (int)(acc % 1000);
					if (take > 0) { s.Dl[c] -= take; s.Evaporated += take; }
				}
				// a loss lowers this cell: a sleeping neighbour still holding MOBILE water wakes (no stranded water);
				// neighbours at or below retention stay asleep, so a settled puddle stays cheap
				if (soakRate > 0 || evapRate > 0 || drinkRate > 0)
					for (int d = 0; d < 4; d++)
					{
						int j = Neighbour(s.W, s.H, c, d);
						if (j >= 0 && s.Dl[j] > p.RetentionDl) s.Calm[j] = 0;
					}
			}
			Compact(s, false);
		}

		/// <summary>§3 step 5: tiers with hysteresis; only a tier change is reported (bounds picture writes). Then the
		/// D3 crop timer: consecutive pulses at CropStandMinTier or above (saturating past CropKillPulses); reported every
		/// pulse from CropKillPulses on, the engine judging each crop by its own exposure; resets below.</summary>
		private static void Tiers(State s, Params p, PulseReport rep)
		{
			// cells that dried during this pulse are reported FIRST (FlowWorks GPT review 2026-10-22): a cell that dried in one
			// sweep and was wetted again in a later one is None now, so the loop below reports its new tier AFTER its drying
			FlushDried(s, rep);
			foreach (int c in s.Occ)
			{
				if (s.Tiers[c] == Tier.Ice) continue; // D10: ice holds its tier until Freeze thaws it; the crop timer pauses
				Tier t0 = s.Tiers[c], t = NextTier(t0, s.Dl[c], p);
				if (t != t0) { s.Tiers[c] = t; rep?.TierChanged.Add((c, t0, t)); }
				if (t >= p.CropStandMinTier)
				{
					if (s.Stand[c] <= p.CropKillPulses) s.Stand[c]++;
					if (s.Stand[c] >= p.CropKillPulses) rep?.CropDrowning.Add((c, s.Stand[c]));
				}
				else s.Stand[c] = 0;
			}
		}

		/// <summary>D3, per crop: a crop's exposure is the pulses it has stood under the sheet, i.e. the lesser of the
		/// cell's consecutive standing pulses and the crop's own age in pulses. It drowns once that reaches
		/// CropKillPulses. Age in ticks rounds down to whole pulses (a crop younger than the delay never drowns).</summary>
		public static bool CropDrowns(int standPulses, int plantAgeTicks, int pulseTicks, Params p)
		{
			if (pulseTicks <= 0) throw new ArgumentOutOfRangeException(nameof(pulseTicks));
			int agePulses = plantAgeTicks <= 0 ? 0 : plantAgeTicks / pulseTicks;
			return Math.Min(standPulses, agePulses) >= p.CropKillPulses;
		}

		private static void FlushDried(State s, PulseReport rep)
		{
			if (rep != null)
				foreach (var (c, was) in s.Dried) rep.TierChanged.Add((c, was, Tier.None));
			s.Dried.Clear();
		}

		public static Tier NextTier(Tier t, int dl, Params p)
		{
			if (dl <= 0) return Tier.None;
			Tier r = t == Tier.None || t == Tier.Ice ? Tier.Film : t;
			if (r < Tier.Sheet && dl >= p.SheetUpDl) r = Tier.Sheet;
			if (r < Tier.Pool && dl >= p.PoolUpDl) r = Tier.Pool;
			if (r == Tier.Pool && dl < p.PoolDownDl) r = Tier.Sheet;
			if (r == Tier.Sheet && dl < p.SheetDownDl) r = Tier.Film;
			return r;
		}

		/// <summary>D10 (spec §5: "a sheet below 0 °C freezes"): a wet cell whose QUANTISED reading (RM_SheetTemp: 1/16 °C, then
		/// deci-°C) is strictly below its fluid's freezing point turns to the Ice tier, keeping its dL; a reading that rounds to
		/// the freezing point itself (water: anything in (-1/16, +1/16) °C reads 0) stays liquid (live K 2026-11-01 froze at
		/// +0.04 °C under the old at-or-below test). Ice thaws
		/// only <see cref="Params.ThawMarginDeciC"/> above it, back to the depth tier its dL calls for. Runs first in the
		/// pulse, so a cell frozen this pulse neither flows nor returns.</summary>
		private static void Freeze(State s, World w, Params p, PulseReport rep)
		{
			foreach (int c in s.Occ)
			{
				FluidRule fr = w.Fluids[s.Fluid[c]];
				Tier t0 = s.Tiers[c];
				if (t0 != Tier.Ice)
				{
					if (fr.NeverFreezes || w.TempDeciC[c] >= fr.FreezeDeciC) continue; // D10: strictly below
					s.Tiers[c] = Tier.Ice;
					s.Calm[c] = 0;
				}
				else
				{
					if (!fr.NeverFreezes && w.TempDeciC[c] < fr.FreezeDeciC + p.ThawMarginDeciC) continue;
					s.Tiers[c] = NextTier(Tier.None, s.Dl[c], p);
					WakeAround(s, w, c);
				}
				rep?.TierChanged.Add((c, t0, s.Tiers[c]));
			}
		}

		/// <summary>D8, owner card 2026-10-22: "sheets lie level". Every connected puddle of SATURATED liquid (cells at or
		/// above retention, same fluid, not ice, not over the sheet cap, joined N/E/S/W; a door is never a member, so its
		/// leak stays slow, D4) is levelled exactly: one surface L over relief r_c, each cell holding clamp(L − r_c,
		/// retention, cap), the dL left over laid 1 dL each on the lowest cells (relief, then index). Diffusion still does
		/// the spreading onto new ground (finite extent, §6 item 6); this removes its slow tail and its 1-dL staircase.
		/// Conserves each puddle to the dL. A puddle whose every cell is asleep is skipped (levelling is idempotent).
		/// Over-cap cells (a lowered cap, D10) are left out and drain by the sweeps.</summary>
		private static void Level(State s, World w, Params p)
		{
			Scratch k = s.Work;
			int[] seen = k.SeenStamp;
			int gen = k.NextSeenGen();
			var comp = k.Comp;
			var stack = k.Stack; stack.Clear();
			foreach (int seed in s.Occ)
			{
				if (seen[seed] == gen || !LevelMember(s, w, p, seed)) continue;
				comp.Clear();
				seen[seed] = gen; stack.Push(seed);
				bool awake = false;
				while (stack.Count > 0)
				{
					int c = stack.Pop();
					comp.Add(c);
					if (s.Calm[c] < p.SleepAfterPulses) awake = true;
					for (int d = 0; d < 4; d++)
					{
						int j = Neighbour(s.W, s.H, c, d);
						if (j < 0 || seen[j] == gen || s.Fluid[j] != s.Fluid[seed] || !LevelMember(s, w, p, j)) continue;
						seen[j] = gen; stack.Push(j);
					}
				}
				if (!awake || comp.Count < 2) continue;
				LevelPuddle(s, p, comp);
			}
		}

		private static bool LevelMember(State s, World w, Params p, int c) =>
			s.Dl[c] >= p.RetentionDl && s.Dl[c] <= p.SheetCapDl && s.Tiers[c] != Tier.Ice
			&& (w.Kinds[c] == Kind.Open || w.Kinds[c] == Kind.Grate);

		private static void LevelPuddle(State s, Params p, List<int> comp)
		{
			int m = comp.Count, R = p.RetentionDl, cap = p.SheetCapDl;
			var rel = new long[m];
			long V = 0, lo = long.MaxValue, hi = long.MinValue;
			for (int k = 0; k < m; k++)
			{
				rel[k] = Relief(s.Salt, comp[k], p.ReliefDl);
				V += s.Dl[comp[k]];
				lo = Math.Min(lo, rel[k] + R); hi = Math.Max(hi, rel[k] + cap);
			}
			long Fill(long L)
			{
				long t = 0;
				for (int k = 0; k < m; k++) t += Math.Max(R, Math.Min(cap, L - rel[k]));
				return t;
			}
			// the highest surface L with Fill(L) ≤ V: Fill(lo) = m·R ≤ V (every member is saturated), Fill(hi) = m·cap ≥ V
			long a = lo, b = hi;
			while (a < b) { long mid = a + (b - a + 1) / 2; if (Fill(mid) <= V) a = mid; else b = mid - 1; }
			long L0 = a, left = V - Fill(L0);
			// the cells that would rise by one at L0 + 1 take the remainder, lowest relief first, then cell index
			var next = new int[m];
			var order = new List<int>(m);
			for (int k = 0; k < m; k++)
			{
				long h0 = L0 - rel[k];
				next[k] = (int)Math.Max(R, Math.Min(cap, h0));
				if (h0 + 1 > R && h0 + 1 <= cap) order.Add(k);
			}
			order.Sort((x, y) => { int r = rel[x].CompareTo(rel[y]); return r != 0 ? r : comp[x].CompareTo(comp[y]); });
			for (int q = 0; q < order.Count && left > 0; q++) { next[order[q]]++; left--; }
			if (left != 0) throw new InvalidOperationException("sheet levelling lost " + left + " dL"); // unreachable: Fill(L0+1) > V
			for (int k = 0; k < m; k++)
			{
				int c = comp[k];
				if (next[k] == s.Dl[c]) continue;
				s.Dl[c] = next[k];
				Touch(s, c);
			}
		}

		/// <summary>Drops dried cells from the wet list (fluid, remainders, timers and tier cleared) and re-sorts if cells
		/// were added. A dried cell is dry: its loss remainders go with it, which is not water (they are &lt; 1 dL).</summary>
		private static void Compact(State s, bool resort)
		{
			if (resort) { s.Occ.Sort(); Dedupe(s.Occ); }
			int k = 0;
			for (int i = 0; i < s.Occ.Count; i++)
			{
				int c = s.Occ[i];
				if (s.Dl[c] > 0) { s.Occ[k++] = c; continue; }
				if (s.Tiers[c] != Tier.None) s.Dried.Add((c, s.Tiers[c]));
				s.Fluid[c] = 0; s.SoakRem[c] = 0; s.EvapRem[c] = 0; s.DrinkRem[c] = 0; s.Stand[c] = 0; s.Calm[c] = 0; s.Tiers[c] = Tier.None;
			}
			s.Occ.RemoveRange(k, s.Occ.Count - k);
		}

		private static void Dedupe(List<int> l)
		{
			int k = 0;
			for (int i = 0; i < l.Count; i++) if (k == 0 || l[k - 1] != l[i]) l[k++] = l[i];
			l.RemoveRange(k, l.Count - k);
		}

		/// <summary>Stage 1: a wet cell the engine has taken over (dug under the sheet, a pond re-formed under it) hands up to
		/// <paramref name="dl"/> of its water to the engine: an internal transfer (Returned) the caller has ALREADY credited,
		/// or, into a limitless body, the disclosed "joined the lake". Returns the dL handed over.</summary>
		public static int HandOver(State s, int cell, int dl, bool toLake)
		{
			int take = Math.Min(dl, s.Dl[cell]);
			if (take <= 0) return 0;
			s.Dl[cell] -= take;
			if (toLake) s.JoinedLake += take; else s.Returned += take;
			Compact(s, false);
			return take;
		}

		/// <summary>"Dry all spilled liquid now" (§3, §6 item 14 D7): a disclosed purge, never a silent one.</summary>
		public static long PurgeAll(State s)
		{
			long sum = 0;
			foreach (int c in s.Occ) { sum += s.Dl[c]; s.Dl[c] = 0; }
			s.Purged += sum;
			Compact(s, false);
			return sum;
		}

		/// <summary>The amount <see cref="PurgeConnected"/> reads as "everything the sheet there holds".</summary>
		/// <summary>Does a spill enter the sheet: the depth engine runs and the liquid is known, and either the inflow's switches
		/// let it (<paramref name="spillsFrom"/>: the overflow master switch and that inflow's own; water, or any liquid while
		/// "other liquids spill" is on) or it is <paramref name="force"/>d (the dev pour's overflow: RM_GodLiquid.PourOverflow).</summary>
		public static bool AcceptsSpill(bool spillsFrom, bool depthEngine, bool hasFluid, bool isWater, bool otherLiquids, bool force) =>
			depthEngine && hasFluid && (force || spillsFrom && (isWater || otherLiquids));

		public const long AllDl = -1;

		/// <summary>RIMMANDRAKE_GIVE_GODMODE_LIQUID_POUR_DRAIN: the dev drain on undug ground. Takes up to <paramref name="maxDl"/>
		/// (<see cref="AllDl"/> = all) from the sheet at <paramref name="start"/> and the wet squares of the same liquid joined to it,
		/// nearest first, counted in <see cref="State.Purged"/> ("dried by hand", a disclosed exit, like <see cref="PurgeAll"/>). The
		/// drained squares and their neighbours wake. <paramref name="touched"/> (optional) gets every square drained. Returns dL
		/// taken; 0 for a dry or off-grid start or any other amount at or below 0.</summary>
		public static long PurgeConnected(State s, int start, long maxDl, List<int> touched = null)
		{
			if (start < 0 || start >= s.Dl.Length || s.Dl[start] <= 0 || (maxDl <= 0 && maxDl != AllDl))
			{
				return 0;
			}
			byte key = s.Fluid[start];
			long left = maxDl == AllDl ? long.MaxValue : maxDl;
			long sum = 0;
			var seen = new HashSet<int> { start };
			var order = new List<int> { start };
			for (int head = 0; head < order.Count && left > 0; head++)
			{
				int c = order[head];
				int take = (int)Math.Min(s.Dl[c], left);
				s.Dl[c] -= take; left -= take; sum += take;
				touched?.Add(c);
				s.Calm[c] = 0;
				for (int d = 0; d < 4; d++)
				{
					int j = Neighbour(s.W, s.H, c, d);
					if (j < 0)
					{
						continue;
					}
					s.Calm[j] = 0;
					if (s.Dl[j] > 0 && s.Fluid[j] == key && seen.Add(j))
					{
						order.Add(j);
					}
				}
			}
			s.Purged += sum;
			Compact(s, false);
			return sum;
		}

		/// <summary>D5 (owner 2026-10-22: <i>"Build for all flowworks liquids."</i>): a burning cell of a burnable spill loses
		/// up to <paramref name="dl"/>; the burned dL is GONE, counted in <see cref="State.Burned"/> (a disclosed exit). The
		/// cell's neighbours wake (a lowered cell lets mobile liquid run in). Returns the dL burned. The caller must not be
		/// iterating <see cref="State.Occ"/> (a cell burned dry is compacted out).</summary>
		public static int Burn(State s, int cell, int dl)
		{
			if (cell < 0 || cell >= s.Dl.Length || dl <= 0) return 0;
			int take = Math.Min(dl, s.Dl[cell]);
			if (take <= 0) return 0;
			s.Dl[cell] -= take; s.Burned += take;
			for (int d = 0; d < 4; d++)
			{
				int j = Neighbour(s.W, s.H, cell, d);
				if (j >= 0) s.Calm[j] = 0;
			}
			s.Calm[cell] = 0;
			if (s.Dl[cell] == 0) Compact(s, false);
			return take;
		}

		// ── persistence (§6 item 4): everything a continuation needs, versioned ──

		public static byte[] Save(State s)
		{
			using (var ms = new MemoryStream())
			using (var bw = new BinaryWriter(ms))
			{
				bw.Write(KernelVersion); bw.Write(s.W); bw.Write(s.H); bw.Write(s.Salt); bw.Write(s.Pulse);
				for (int i = 0; i < SourceCount; i++) bw.Write(s.In[i]);
				bw.Write(s.Returned); bw.Write(s.JoinedLake); bw.Write(s.Soaked); bw.Write(s.Evaporated); bw.Write(s.Burned); bw.Write(s.Purged);
				bw.Write(s.Drunk);
				// sparse: only wet cells carry state (a dry cell's fields are all zero by Compact)
				bw.Write(s.Occ.Count);
				foreach (int c in s.Occ)
				{
					bw.Write(c); bw.Write(s.Dl[c]); bw.Write(s.Fluid[c]); bw.Write(s.SoakRem[c]); bw.Write(s.EvapRem[c]);
					bw.Write((byte)s.Tiers[c]); bw.Write(s.Stand[c]); bw.Write(s.Calm[c]); bw.Write(s.DrinkRem[c]);
				}
				bw.Flush();
				return ms.ToArray();
			}
		}

		public static State Load(byte[] data)
		{
			using (var br = new BinaryReader(new MemoryStream(data)))
			{
				int ver = br.ReadInt32();
				if (ver != KernelVersion && ver != 2) throw new InvalidDataException("sheet kernel version " + ver + ", this build reads " + KernelVersion);
				int w = br.ReadInt32(), h = br.ReadInt32();
				var s = new State(w, h, br.ReadUInt32());
				s.Pulse = br.ReadInt64();
				int sources = ver == 2 ? SourceCountV2 : SourceCount;
				for (int i = 0; i < sources; i++) s.In[i] = br.ReadInt64();
				s.Returned = br.ReadInt64(); s.JoinedLake = br.ReadInt64(); s.Soaked = br.ReadInt64();
				s.Evaporated = br.ReadInt64(); s.Burned = br.ReadInt64(); s.Purged = br.ReadInt64();
				if (ver >= 3) s.Drunk = br.ReadInt64();
				int nWet = br.ReadInt32();
				for (int k = 0; k < nWet; k++)
				{
					int c = br.ReadInt32();
					s.Dl[c] = br.ReadInt32(); s.Fluid[c] = br.ReadByte(); s.SoakRem[c] = br.ReadInt32(); s.EvapRem[c] = br.ReadInt32();
					s.Tiers[c] = (Tier)br.ReadByte(); s.Stand[c] = br.ReadInt32(); s.Calm[c] = br.ReadByte();
					if (ver >= 3) s.DrinkRem[c] = br.ReadInt32();
					s.Occ.Add(c);
				}
				s.Occ.Sort();
				return s;
			}
		}

		/// <summary>A stable 64-bit FNV-1a over the whole persisted state (the save bytes are canonical).</summary>
		public static ulong Hash(State s)
		{
			ulong h = 14695981039346656037UL;
			foreach (byte b in Save(s)) { h ^= b; h *= 1099511628211UL; }
			return h;
		}
	}

	/// <summary>CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED, save/load round 3: the ONE temperature the kernel reads for a cell,
	/// quantised at read on every path (outdoor, constant, indoor) to the save's own grid, 1/16 °C truncated toward zero
	/// (vanilla TemperatureVacuumSaveLoad.TempFloatToShort), and everything the kernel derives from it (freezing's deci-°C,
	/// evaporation's milli-dL) derived from that integer alone. A live game and its load therefore feed the kernel the same
	/// numbers whenever the game's own readings agree to the grid; the old path computed evaporation from the raw float, so a
	/// sub-grid gap (diag_loadtwice read 7.0745 live vs 7.0625 after load) could change EvapMilliDl, and with it the carried
	/// milli-dL remainder, whenever the formula sat near a rounding edge (at 7.07 °C, open sky, both round to 74: not proven to
	/// be THE split; ProofSheetHash's inputs/rem parts name the carrier on the live rerun). Verse-free, so the selftest proves it.</summary>
	public static class RM_SheetTemp
	{
		public const int PerDegree = 16;

		/// <summary>°C → sixteenths, exactly as a save stores a room's temperature.</summary>
		public static int ToSixteenths(float c)
		{
			if (float.IsNaN(c)) c = 0f;
			c = Math.Max(-273.15f, Math.Min(1000f, c));
			return (int)(c * PerDegree);
		}

		/// <summary>The °C a save hands back for <paramref name="q"/> sixteenths (exact in a float).</summary>
		public static float FromSixteenths(int q) => q / (float)PerDegree;

		/// <summary>°C on the save's grid: what a load of this value reads.</summary>
		public static float Quantise(float c) => FromSixteenths(ToSixteenths(c));

		/// <summary>CANAL_OVERFLOW round 4 (live H, same tick: 8.909965 °C live, 8.88128 °C loaded): a planet tile's base
		/// temperature on the save's grid, exactly as vanilla writes and reads it (SurfaceLayer: ushort
		/// RoundToInt((t + 300) * 10), loaded as /10 - 300). A world never saved since it was made keeps the finer value.
		/// Idempotent; moves a value by at most 0.05 °C.</summary>
		public static float TileTempSaveGrid(float t)
		{
			float scaled = (t + 300f) * 10f;
			int r = (int)Math.Round((double)scaled); // UnityEngine.Mathf.RoundToInt: Math.Round, ties to even
			ushort u = (ushort)(r < 0 ? 0 : r > 65535 ? 65535 : r);
			return (float)(int)u / 10f - 300f;
		}

		/// <summary>The kernel's deci-°C (freezing, boiling), integer from the sixteenths, half away from zero.</summary>
		public static int DeciC(int q)
		{
			int n = q * 10;
			return n >= 0 ? (n + PerDegree / 2) / PerDegree : -((-n + PerDegree / 2) / PerDegree);
		}

		/// <summary>Evaporation per pulse in milli-dL at <paramref name="q"/> sixteenths: none at or below 0 °C, else
		/// dryCmPerDayAt20C × min(maxFactor, t/20) × roofFactor (the formula ClassifyCell used, now fed the grid value only).</summary>
		public static int EvapMilliDl(int q, float dryCmPerDayAt20C, float maxFactor, float roofFactor, int dlPerCm, float pulsesPerDay)
		{
			if (q <= 0 || pulsesPerDay <= 0f) return 0;
			float t = FromSixteenths(q);
			double evapCm = dryCmPerDayAt20C * Math.Min(maxFactor, t / 20f) * roofFactor;
			return (int)Math.Round(evapCm * dlPerCm * 1000.0 / pulsesPerDay, MidpointRounding.AwayFromZero);
		}
	}

	/// <summary>D5 widened (owner 2026-10-22: <i>"Build for all flowworks liquids."</i>): every FlowWorks liquid spills as a
	/// sheet, and each follows its own FluidDef. Verse-free, so the selftest proves the mapping: the component feeds it the
	/// FluidDef's fields.</summary>
	public static class RM_SheetFluidMath
	{
		/// <summary>The kernel rule for a fluid from its properties. Viscosity is <paramref name="ticksPerTile"/> (water 60): a
		/// thicker liquid soaks in and dries slower by 60 / ticksPerTile (floor 10%). A hot liquid dries 3x faster. A liquid
		/// that is not burnable, not hot and not slippery freezes like water at 0 °C (water, icy water, blood, poisoned water);
		/// fuels, slimes and hot liquids never freeze. An authored percent (0 or more) overrides the derived one.</summary>
		public static RM_SheetMath.FluidRule RuleFor(bool burnable, bool hot, bool slippery, int ticksPerTile, int soakPercent,
			int evapPercent)
		{
			int v = ticksPerTile <= 60 ? 1000 : Math.Max(100, 60000 / ticksPerTile);
			bool freezes = !burnable && !hot && !slippery;
			return new RM_SheetMath.FluidRule
			{
				InfiltrationPermille = soakPercent >= 0 ? soakPercent * 10 : v,
				EvaporationPermille = evapPercent >= 0 ? evapPercent * 10 : (hot ? 3 * v : v),
				FreezeDeciC = 0,
				NeverFreezes = !freezes,
			};
		}

		/// <summary>Real spill numbers (Transient/pile_2026-10-22/fuel_spill_research.md): a liquid that boils below the air
		/// temperature (liquid propane, -42 °C) is boiled off by heat from the ground, not dried by the air, so it loses a fixed
		/// depth per hour whatever the roof or the warmth. Returns milli-dL per pulse; 0 when <paramref name="cmPerHour"/> is 0.</summary>
		public static int BoilMilliDlPerPulse(float cmPerHour, int dlPerCm, float pulsesPerDay) =>
			cmPerHour <= 0f || pulsesPerDay <= 0f ? 0 : (int)Math.Round(cmPerHour * 24f * dlPerCm * 1000f / pulsesPerDay);

		/// <summary>Ticks for a burning spill to lose one notch (<paramref name="cmPerNotch"/>) at a real pool-fire regression
		/// rate of <paramref name="mmPerMinute"/> in game minutes (<paramref name="ticksPerHour"/> / 60 ticks), divided by the
		/// burn-rate dial. Gasoline ~4 mm/min, liquid propane ~8, jet fuel ~3 (fuel_spill_research.md).</summary>
		public static int SheetBurnTicksPerNotch(float mmPerMinute, int cmPerNotch, int ticksPerHour, float rateDial)
		{
			float r = rateDial < 0.05f ? 0.05f : rateDial;
			float mm = mmPerMinute < 0.01f ? 0.01f : mmPerMinute;
			return Math.Max(1, (int)Math.Round(cmPerNotch * 10f / mm * ticksPerHour / 60f / r));
		}

		/// <summary>A standing sheet of this liquid puts out a fire on its square: any liquid that does not burn.</summary>
		public static bool PutsOutFire(bool burnable) => !burnable;

		/// <summary>The burning front reaches a neighbouring square of burnable spill <paramref name="ticksPerCell"/> (scaled by
		/// the front speed) after the square it comes from lit: RM_FireMath.FrontDue, the one front of every burnable liquid.</summary>
		public static bool FrontReaches(int litTick, int now, int ticksPerCell, float speed) =>
			now >= RM_FireMath.FrontDue(litTick, ticksPerCell, speed);

		/// <summary>RIMMANDRAKE_SLOW_TAR_FIRE_IT_WENT_UP_IN_A_WHOOSH (his walk 2026-11-25: "Tar burns slowly, catches slowly, like dry
		/// grass."): a creeping-fuse spill (tar, white slime) spreads square to square as a vanilla grass fire does, by chance.
		/// Vanilla Fire.TrySpread picks a near square 80% of the time, one of 8 (ManualRadialPattern 1..8), every SpreadInterval
		/// ticks, which is 150 at fire size 1 (Fire.SpreadInterval). So one burning square lights a given neighbour with chance
		/// 0.8 / 8 per 150 ticks; over a check of <paramref name="checkTicks"/> that is 0.1 * checkTicks / 150, speed-scaled.</summary>
		public const float VanillaNearSpread = 0.8f / 8f;
		public const int VanillaSpreadIntervalTicks = 150;

		public static float CreepingCatchChance(int checkTicks, float speed)
		{
			float p = VanillaNearSpread * checkTicks / VanillaSpreadIntervalTicks * (speed <= 0.01f ? 0.01f : speed);
			return p > 1f ? 1f : p;
		}

		/// <summary>The expected ticks for one burning creeping square to light a given neighbour (1 / chance per check).</summary>
		public static float CreepingTicksPerNeighbour(int checkTicks, float speed) => checkTicks / CreepingCatchChance(checkTicks, speed);

		/// <summary>dL a burning square loses over <paramref name="ticks"/>: one notch (<paramref name="dlPerNotch"/>) every
		/// <paramref name="ticksPerNotch"/>, the remainder carried in <paramref name="acc"/> (RM_FireMath.DlDue).</summary>
		public static int BurnDue(ref int acc, int ticks, int ticksPerNotch, int dlPerNotch) =>
			(int)Math.Min(int.MaxValue, RM_FireMath.DlDue(ref acc, ticks, ticksPerNotch, dlPerNotch));
	}
}
