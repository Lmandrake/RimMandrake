using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// fountain_liquid_reads_by_motion (FlowWorks 0.2.0): the moving liquid of a fountain as a PURE FUNCTION of the tick,
	/// the design, the liquid and the flow drawn. A port of the proven offline model
	/// (art_source/Fountain/jet.py, the "ribbon" algorithm; design/concepts/FlowWorks/version/next_version/
	/// fountain_design_2026-11-30.md): near each spout the liquid is a continuous ribbon along its ballistic arc; it breaks
	/// into pieces after a break age set by ONE thickness number per liquid (theta). Thin water breaks into many small clear
	/// drops with rings where they land; chemfuel is a thinner, lighter, finer spray; mucus breaks early into big clumps tied
	/// by strands and lands in splats; tar never breaks: a rope that oozes to the basin, with gobs and sputters.
	/// Nothing is stored between frames: frame(tick) == frame(tick + period) by construction.
	/// Left out of the port (the game has no input for them yet): wind, mist, fire, the gauge schedule.
	/// Units: pixels of the 256 x 384 picture canvas (256 px a cell), y down. Verse-free (SelfTest FountainJetChecks.cs).
	/// </summary>
	public static class RM_FountainJetMath
	{
		public const float G = 1100f;          // px/s^2 (jet.py G)
		public const float Wall = 44f;         // basin water surface to the ground, px (jet.py WALL)
		public const int Tps = 60;
		public const int PeriodTicks = 240;    // the loop period (jet.py Case.period_ticks)

		public enum QuadKind { Ribbon = 0, Blob = 1, Strand = 2, Ring = 3 }

		/// <summary>One drawn piece. Ribbon/Strand: a segment (X0,Y0)-(X1,Y1) of width W0..W1. Blob: centre (X0,Y0), long
		/// half-axis (X1,Y1) (a vector), short half-axis W0. Ring: centre (X0,Y0), radii (W0, W1). Colour 0..255.</summary>
		public struct Quad
		{
			public QuadKind Kind;
			public float X0, Y0, X1, Y1, W0, W1;
			public byte R, G, B, A;
			public bool Core;                  // a ribbon's lit core (drawn over its body)
			public StreamKind From;            // the stream that drew it (the spill sheet is the same for every liquid)
			public bool Flight;                // a piece in flight after its stream broke (not a landing, splat or fleck)
		}

		public struct Look
		{
			public string Name;
			public float Theta;                // the ONE thickness number: 0 thin ... 1 very thick
			public byte[] Body, Core, Hi, SurfDark, SurfLight;
			public float StreamScale;
			public float Density;

			public float VScale => 1f - 0.72f * (float)Math.Pow(Theta, 1.4);
			public float BreakFrac => 0.5f + 0.45f * Theta + (Theta > 0.8f ? 6f * (Theta - 0.8f) : 0f);
			public float BreakFor(StreamKind k)
			{
				float m = k == StreamKind.Arc ? 0.6f : k == StreamKind.Curtain ? 0.3f : 1f;
				float frac = 1f - (1f - BreakFrac) * m;
				return frac * (float)Math.Pow(StreamScale, 0.48);
			}
			public float PieceRate => 3f + 70f * (1f - Theta) * (1f - Theta);
			public float PieceR => (0.9f + 4.2f * Theta) * StreamScale;
			public float Spread => 4f + 30f * (1f - Theta);
			public float WidthK => (1f + 1.3f * Theta) * StreamScale;
			public float Bead => Theta < 0.8f ? 2.2f * Theta * (1f - Theta) : 0.38f;
			public float StrandSeconds => 0.35f * Math.Max(0f, 1f - Math.Abs(Theta - 0.6f) / 0.3f);
			public float SputterRate => 1.4f * Math.Max(0f, (Theta - 0.75f) / 0.25f);
			public float Ripple => Math.Max(0f, 1f - 1.6f * Theta);
		}

		// jet.py LIQUIDS (body, core, hi) and paint.py PIGMENTS (surface dark, light): one row per motion kind
		public static readonly Look Water = new Look { Name = "water", Theta = 0.05f, StreamScale = 1f, Density = 1f,
			Body = new byte[] { 140, 190, 235, 185 }, Core = new byte[] { 210, 234, 252, 215 }, Hi = new byte[] { 255, 255, 255, 240 },
			SurfDark = new byte[] { 36, 65, 78 }, SurfLight = new byte[] { 139, 181, 189 } };
		public static readonly Look Chemfuel = new Look { Name = "chemfuel", Theta = 0.012f, StreamScale = 0.70f, Density = 0.58f,
			Body = new byte[] { 205, 140, 55, 170 }, Core = new byte[] { 235, 185, 105, 200 }, Hi = new byte[] { 255, 240, 200, 230 },
			SurfDark = new byte[] { 66, 40, 21 }, SurfLight = new byte[] { 176, 113, 51 } };
		public static readonly Look Mucus = new Look { Name = "mucus", Theta = 0.6f, StreamScale = 1f, Density = 1f,
			Body = new byte[] { 150, 168, 62, 225 }, Core = new byte[] { 196, 206, 96, 240 }, Hi = new byte[] { 238, 244, 186, 225 },
			SurfDark = new byte[] { 51, 57, 31 }, SurfLight = new byte[] { 141, 151, 83 } };
		public static readonly Look Tar = new Look { Name = "tar", Theta = 0.93f, StreamScale = 1f, Density = 1f,
			Body = new byte[] { 24, 19, 14, 245 }, Core = new byte[] { 48, 38, 28, 250 }, Hi = new byte[] { 150, 132, 112, 215 },
			SurfDark = new byte[] { 11, 12, 12 }, SurfLight = new byte[] { 68, 62, 53 } };

		public static Look LookFor(FountainMotionKind kind)
		{
			switch (kind)
			{
				case FountainMotionKind.ChemfuelFineSpray: return Chemfuel;
				case FountainMotionKind.MucusClumpSplatter: return Mucus;
				case FountainMotionKind.TarOozeSputter: return Tar;
				default: return Water;
			}
		}

		public enum StreamKind { Jet, Arc, Curtain, Path, Spill }
		public enum Landing { Water, Ground, Bowl }

		public sealed class Stream
		{
			public StreamKind Kind;
			public float Ox, Oy;
			public float Vx, Vy, Vz;
			public float ZLand;
			public float Width = 4f;
			public Landing Land = Landing.Water;
			public float[] Path;               // kind Path: x0,y0,x1,y1,... from the source down
			public int Sid;
			public float StartsAbove;
		}

		public sealed class Design
		{
			public char Key;
			public float Wcx, Wcy, Wa, Wb;     // basin water ellipse on the canvas
			public Stream[] Streams;
			public float[] Bowl;               // A's upper bowl: cx, cy, a, b
			public float[] Spring;             // C's well: cx, cy, r
			public Stream Relief;
			public float K => Wb / Wa;
			public bool InWater(float x, float y)
			{
				float u = (x - Wcx) / Wa, v = (y - Wcy) / Wb;
				return u * u + v * v < 1f;
			}
		}

		// measured on the aligned wet pictures (jet.py DESIGNS, grid views 2026-11-30)
		public static readonly Design A = new Design
		{
			Key = 'A', Wcx = 128, Wcy = 234, Wa = 105, Wb = 56, Bowl = new float[] { 128, 84, 44, 22 },
			Streams = new[]
			{
				new Stream { Kind = StreamKind.Jet, Ox = 128, Oy = 83, Vz = 362, ZLand = 0f, Width = 5f, Land = Landing.Bowl, Sid = 1 },
				new Stream { Kind = StreamKind.Curtain, Ox = 86, Oy = 104, Vx = -16, Vy = -6, ZLand = -111f, Width = 11f, Sid = 2 },
				new Stream { Kind = StreamKind.Curtain, Ox = 110, Oy = 110, Vx = -10, Vy = 20, ZLand = -128f, Width = 9f, Sid = 3 },
				new Stream { Kind = StreamKind.Curtain, Ox = 146, Oy = 110, Vx = 10, Vy = 20, ZLand = -128f, Width = 9f, Sid = 6 },
				new Stream { Kind = StreamKind.Curtain, Ox = 170, Oy = 104, Vx = 16, Vy = -6, ZLand = -111f, Width = 11f, Sid = 4 },
				new Stream { Kind = StreamKind.Spill, Ox = 129, Oy = 291, Vy = 34, ZLand = -43f, Width = 22f, Land = Landing.Ground, Sid = 5 },
			},
		};
		public static readonly Design B = new Design
		{
			Key = 'B', Wcx = 128, Wcy = 236, Wa = 104, Wb = 55,
			Streams = new[]
			{
				new Stream { Kind = StreamKind.Jet, Ox = 128, Oy = 47, Vz = 273, ZLand = -2f, Width = 4.4f, Land = Landing.Bowl, Sid = 1 },
				new Stream { Kind = StreamKind.Arc, Ox = 84, Oy = 84, Vx = -92, Vz = 22, ZLand = -142f, Width = 7f, Sid = 2 },
				new Stream { Kind = StreamKind.Arc, Ox = 172, Oy = 84, Vx = 92, Vz = 22, ZLand = -142f, Width = 7f, Sid = 3 },
				new Stream { Kind = StreamKind.Spill, Ox = 128, Oy = 290, Vy = 34, ZLand = -45f, Width = 30f, Land = Landing.Ground, Sid = 4 },
			},
		};
		public static readonly Design C = new Design
		{
			Key = 'C', Wcx = 129, Wcy = 252, Wa = 100, Wb = 50, Spring = new float[] { 130, 92, 13 },
			Relief = new Stream { Kind = StreamKind.Jet, Ox = 130, Oy = 96, Vz = 275, ZLand = -12f, Width = 5f, Land = Landing.Bowl, Sid = 3, StartsAbove = 0.25f },
			Streams = new[]
			{
				new Stream { Kind = StreamKind.Path, Ox = 126, Oy = 98, Width = 8.5f, Sid = 1, Path = new float[]
					{ 126, 98, 120, 110, 114, 124, 119, 140, 110, 158, 116, 176, 108, 196, 115, 218, 112, 246 } },
				new Stream { Kind = StreamKind.Path, Ox = 134, Oy = 98, Width = 8.5f, Sid = 4, Path = new float[]
					{ 134, 98, 141, 112, 147, 128, 140, 146, 149, 166, 141, 186, 148, 208, 143, 246 } },
				new Stream { Kind = StreamKind.Spill, Ox = 129, Oy = 303, Vy = 30, ZLand = -50f, Width = 26f, Land = Landing.Ground, Sid = 2 },
			},
		};

		public static Design DesignFor(FountainDesign d)
		{
			switch (d)
			{
				case FountainDesign.SpoutPillar: return B;
				case FountainDesign.CairnSpring: return C;
				default: return A;
			}
		}

		// ------------------------------------------------------------------------------------------- pure helpers
		/// <summary>A float in [0,1) from integer keys: splitmix64 (jet.py hash01). Pure.</summary>
		public static double Hash01(long a, long b, long c, long d = long.MinValue)
		{
			ulong x = 0x9E3779B97F4A7C15UL;
			x = Mix(x, a); x = Mix(x, b); x = Mix(x, c);
			if (d != long.MinValue) x = Mix(x, d);
			return (x >> 11) / (double)(1UL << 53);
		}

		private static ulong Mix(ulong x, long k)
		{
			unchecked
			{
				x = (x ^ (ulong)k) * 0xBF58476D1CE4E5B9UL;
				x ^= x >> 31;
				x *= 0x94D049BB133111EBUL;
				x ^= x >> 29;
				return x;
			}
		}

		public static float FlowWidth(float f)
		{
			f = Math.Max(f, 0f);
			return 0.12f + 0.88f * (float)Math.Pow(Math.Min(f, 1f), 0.75) + 0.46f * (float)Math.Log(1 + Math.Max(f - 1f, 0f));
		}

		public static float FlightTime(float vz, float dz) => (vz + (float)Math.Sqrt(Math.Max(vz * vz - 2 * G * dz, 0f))) / G;

		private static float HeadCap(float maxHeadCells) => (float)Math.Sqrt(2 * G * 256f * Math.Max(0f, maxHeadCells));

		public static float VerticalSpeed(Stream st, Look lq, float flow, float maxHeadCells)
		{
			float active = Math.Max(flow - st.StartsAbove, 0f);
			float vz = st.Vz * lq.VScale * (float)Math.Sqrt(active);
			if (st.Kind == StreamKind.Jet) vz = Math.Min(vz, HeadCap(maxHeadCells));
			return vz;
		}

		/// <summary>The coherent liquid's screen position and screen velocity at age tau (no wind).</summary>
		private static void Ballistic(Stream st, Look lq, float flow, float maxHead, float tau, float K,
			out float sx, out float sy, out float z, out float dvx, out float dvy)
		{
			float sp = (float)Math.Sqrt(Math.Max(flow, 0f)) * lq.VScale;
			float vx = st.Vx * sp, vy = st.Vy * sp;
			float vz = VerticalSpeed(st, lq, flow, maxHead);
			z = vz * tau - 0.5f * G * tau * tau;
			sx = st.Ox + vx * tau;
			sy = st.Oy + vy * tau * K - z;
			dvx = vx;
			dvy = vy * K - (vz - G * tau);
		}

		private static float PeriodSeconds => PeriodTicks / (float)Tps;

		/// <summary>The whole frame at this tick: the pieces of liquid to draw, in canvas pixels. Reads only (tick mod the
		/// period), the design, the liquid, the flow drawn (the supply ratio; 1 = full) and the player's maximum head.</summary>
		public static List<Quad> Frame(List<Quad> into, FountainDesign design, FountainMotionKind kind, float flow, float maxHeadCells, int tick, bool spillToDitch = false)
		{
			into ??= new List<Quad>();
			into.Clear();
			if (!(flow > 0.02f)) return into;
			Design d = DesignFor(design);
			Look lq = LookFor(kind);
			int r = tick % PeriodTicks;
			if (r < 0) r += PeriodTicks;
			float t = r / (float)Tps;
			foreach (Stream st in d.Streams)
			{
				int i0 = into.Count;
				if (st.Kind == StreamKind.Path) PathStream(into, d, st, lq, flow, t);
				else if (st.Kind == StreamKind.Spill) Outlet(into, d, st, lq, flow, t, spillToDitch);
				else BallisticStream(into, d, st, lq, flow, maxHeadCells, t);
				Tag(into, i0, st.Kind);
			}
			if (d.Spring != null)
			{
				int i0 = into.Count;
				SpringDome(into, d, lq, flow, t);
				Tag(into, i0, StreamKind.Path);
				if (d.Relief != null && flow > d.Relief.StartsAbove)
				{
					i0 = into.Count;
					BallisticStream(into, d, d.Relief, lq, flow, maxHeadCells, t);
					Tag(into, i0, StreamKind.Jet);
				}
			}
			return into;
		}

		private static void Tag(List<Quad> q, int from, StreamKind kind)
		{
			for (int i = from; i < q.Count; i++)
			{
				Quad x = q[i];
				x.From = kind;
				q[i] = x;
			}
		}

		private static void Add(List<Quad> q, QuadKind k, float x0, float y0, float x1, float y1, float w0, float w1, byte[] c, float alphaScale = 1f, bool core = false)
		{
			q.Add(new Quad
			{
				Kind = k, X0 = x0, Y0 = y0, X1 = x1, Y1 = y1, W0 = w0, W1 = w1,
				R = c[0], G = c[1], B = c[2],
				A = (byte)Math.Max(0, Math.Min(255, (int)Math.Round((c.Length > 3 ? c[3] : 255) * alphaScale))),
				Core = core,
			});
		}

		private static void RibbonRun(List<Quad> q, float[] xs, float[] ys, float[] ws, int n, Look lq, bool sheet)
		{
			for (int i = 0; i + 1 < n; i++)
			{
				Add(q, QuadKind.Ribbon, xs[i], ys[i], xs[i + 1], ys[i + 1], ws[i], ws[i + 1], lq.Body);
				if (lq.Theta < 0.8f || !sheet)
				{
					Add(q, QuadKind.Ribbon, xs[i], ys[i], xs[i + 1], ys[i + 1], ws[i] * 0.45f, ws[i + 1] * 0.45f, lq.Core, 1f, true);
				}
			}
		}

		private static void BallisticStream(List<Quad> q, Design d, Stream st, Look lq, float supply, float maxHead, float t)
		{
			float P = PeriodSeconds, K = d.K;
			if (st.Kind == StreamKind.Jet && maxHead <= 0f) return;
			float level = Math.Min(st.ZLand, -0.5f);
			float deep = st.Land == Landing.Water ? level - Wall : level;
			float vzFull = VerticalSpeed(st, lq, supply, maxHead);
			float tFull = FlightTime(vzFull, deep) + 0.10f;
			bool sheet = st.Kind == StreamKind.Curtain;
			float w0 = st.Width * (sheet ? lq.StreamScale : lq.WidthK);
			int seed = st.Sid * 1000 + d.Key;
			float frac = lq.BreakFor(st.Kind);

			float BreakAt(float vz, float land)
			{
				float res = frac * land;
				if (st.Kind == StreamKind.Jet) res = Math.Min(res, vz / G);   // a capped head holds the jet to its apex (jet_frac 1)
				return res;
			}

			// ---- the coherent ribbon, from the spout to its break (or to the landing)
			int nseg = lq.Theta < 0.3f ? 14 : 26;
			float land = FlightTime(vzFull, level);
			float reach = Math.Min(BreakAt(vzFull, land), land);
			nseg = Math.Max(2, (int)Math.Round(nseg * reach / Math.Max(land, 1e-6f)));
			float active = Math.Max(supply - st.StartsAbove, 0f);
			if (active > 0.02f && reach > 0f)
			{
				var xs = new float[nseg + 1];
				var ys = new float[nseg + 1];
				var ws = new float[nseg + 1];
				for (int i = 0; i <= nseg; i++)
				{
					float age = reach * i / nseg;
					float s = t - age;
					Ballistic(st, lq, supply, maxHead, age, K, out xs[i], out ys[i], out _, out _, out _);
					float sput = SputterGate(st, lq, s);
					float bead = 1f + lq.Bead * (sheet && lq.Theta < 0.8f ? 0.45f : 1f) * (float)Math.Sin(2 * Math.PI * s / P * 16 + st.Sid);
					float w = w0 * FlowWidth(active) * bead * (1f - 0.7f * sput);
					if (sheet) w *= 0.85f + 0.25f * (1f - lq.Theta) * Math.Min(age / 0.25f, 1f);
					else
					{
						w *= 1f - 0.35f * Math.Min(age / Math.Max(tFull, 1e-3f), 1f);
						if (st.Kind == StreamKind.Jet) w *= 1f + 0.27f * (float)Math.Log(1 + Math.Max(active - 1f, 0f));
					}
					ws[i] = w;
				}
				RibbonRun(q, xs, ys, ws, nseg + 1, lq, sheet);
			}

			// where the unbroken ribbon reaches the surface (tar's rope, a sheet's foot): a landing emitter
			if (active > 0.02f && lq.BreakFor(st.Kind) >= 0.85f && st.Kind != StreamKind.Jet)
			{
				float vzNow = st.Vz * (float)Math.Sqrt(supply) * lq.VScale;
				float tl = FlightTime(vzNow, st.ZLand);
				Ballistic(st, lq, supply, maxHead, tl, K, out float fx, out float fy, out _, out _, out _);
				LandingEmitter(q, d, st, lq, supply, t, fx, fy);
			}
			else if (st.Kind == StreamKind.Jet && lq.BreakFrac > 1f && active > 0.02f)
			{
				LandingEmitter(q, d, st, lq, supply, t, st.Ox, st.Oy + 1f);
			}

			// ---- the pieces, launched at discrete times, drawn only after their own break age
			float dt = 1f / lq.PieceRate;
			if (sheet) dt /= 2.2f;
			int N = Math.Max(1, (int)Math.Round(P / dt));
			dt = P / N;                                             // a whole number of launches a loop: periodic
			int k1 = (int)Math.Floor(t / dt), k0 = (int)Math.Floor((t - tFull) / dt);
			float vzk = VerticalSpeed(st, lq, supply, maxHead);
			float tl0 = FlightTime(vzk, level);
			float jsp = lq.Spread * (0.4f + 0.6f * (float)Math.Sqrt(Math.Max(supply, 0f)));
			float radiusFlow = Math.Min(Math.Max(supply - st.StartsAbove, 0f), 2.5f);
			float prevX = 0, prevY = 0, prevSince = 0;
			bool prevLive = false;
			for (int k = k0; k <= k1; k++)
			{
				int kn = ((k % N) + N) % N;
				float sk = k * dt, ag = t - sk;
				float h1 = (float)Hash01(kn, seed, 1), h2 = (float)Hash01(kn, seed, 2), h3 = (float)Hash01(kn, seed, 3);
				float h4 = (float)Hash01(kn, seed, 4), h5 = (float)Hash01(kn, seed, 5);
				float bk = Math.Min(BreakAt(vzk, tl0) * (0.88f + 0.24f * h1), tl0 * 1.02f);
				if (lq.BreakFor(st.Kind) > 1f) bk = tl0 * 2f;
				float ang = (float)(2 * Math.PI * h2);
				float jx = jsp * (float)Math.Cos(ang) * h3, jy = jsp * (float)Math.Sin(ang) * h3, jz = jsp * (h4 - 0.5f) * 0.6f;
				if (st.Kind == StreamKind.Jet) jz = Math.Min(jz, 0f);   // drops never kick above a capped jet's apex
				float lat = sheet ? (h5 - 0.5f) * st.Width * lq.WidthK * 0.9f : 0f;
				Ballistic(st, lq, supply, maxHead, ag, K, out float bx, out float by, out float bz, out float bdx, out float bdy);
				float since = Math.Max(ag - bk, 0f);
				float px = bx + jx * since + lat, py = by + (jy * K - jz) * since, pz = bz + jz * since;
				float dvx = bdx + jx, dvy = bdy + jy * K - jz;
				float zl = level;
				if (st.Land == Landing.Water && !d.InWater(px, py)) zl = level - Wall;
				bool live = ag > bk && pz > zl && supply > st.StartsAbove + 0.02f;
				if (live)
				{
					float rr = lq.PieceR * (0.6f + 0.8f * h4) * (0.6f + 0.4f * (float)Math.Sqrt(radiusFlow));
					float stretch = Math.Min(Math.Max((float)Math.Sqrt(dvx * dvx + dvy * dvy) * 0.012f * (1f - lq.Theta), 0f), 4f);
					float v = (float)Math.Sqrt(dvx * dvx + dvy * dvy) + 1e-6f;
					byte[] col = lq.Theta < 0.5f ? lq.Core : lq.Body;
					float aScale = lq.Theta < 0.5f ? 0.75f + 0.25f * h3 : 1f;
					Add(q, QuadKind.Blob, px, py, dvx / v * rr * (1f + stretch), dvy / v * rr * (1f + stretch), rr, rr, col, aScale);
					Quad flying = q[q.Count - 1];
					flying.Flight = true;
					q[q.Count - 1] = flying;
					if (lq.StrandSeconds > 0f && prevLive && since < lq.StrandSeconds && prevSince < lq.StrandSeconds)
					{
						float dx = px - prevX, dy = py - prevY;
						if (dx * dx + dy * dy < 26f * 26f)
						{
							float sw = 0.9f * (1f - Math.Max(since, prevSince) / lq.StrandSeconds) + 0.3f;
							Add(q, QuadKind.Strand, prevX, prevY, px, py, sw, sw, new byte[] { lq.Body[0], lq.Body[1], lq.Body[2], 200 });
						}
					}
				}
				prevLive = live; prevX = px; prevY = py; prevSince = since;
				PieceLanding(q, d, st, lq, supply, maxHead, t, sk, bk, tl0, jx, jy, jz, lat, kn, seed);
			}
			if (lq.SputterRate > 0f) Sputters(q, d, st, lq, supply, maxHead, t, seed);
			if (lq.Theta > 0.8f && st.Kind != StreamKind.Jet) Gob(q, st, lq, supply, t);
		}

		private static void PieceLanding(List<Quad> q, Design d, Stream st, Look lq, float supply, float maxHead, float t,
			float sk, float bk, float tl, float jx, float jy, float jz, float lat, int kn, int seed)
		{
			if (lq.BreakFrac > 1f) return;
			float sinceLand = t - (sk + tl);
			float life = 0.45f + 1.3f * lq.Theta;
			if (sinceLand < 0f || sinceLand >= life || tl <= bk || supply <= st.StartsAbove + 0.02f) return;
			Ballistic(st, lq, supply, maxHead, tl, d.K, out float bx, out float by, out _, out _, out _);
			float since = Math.Max(tl - bk, 0f);
			float x = bx + jx * since + lat, y = by + (jy * d.K - jz) * since;
			if (st.Land == Landing.Water && !d.InWater(x, y)) y += Wall;
			float a = sinceLand / life;
			if (lq.Theta < 0.4f)
			{
				float rr = 1.5f + 7f * a;
				Add(q, QuadKind.Ring, x, y, 0, 0, rr, rr * d.K, new byte[] { lq.Hi[0], lq.Hi[1], lq.Hi[2], (byte)((1f - a) * 120f) });
			}
			else
			{
				float rr = lq.PieceR * (1.2f + 0.8f * (float)Math.Sqrt(a));
				Add(q, QuadKind.Blob, x, y, rr * 1.4f, 0f, rr * 0.45f, rr * 0.45f,
					new byte[] { lq.Body[0], lq.Body[1], lq.Body[2], (byte)(230f * (1f - a * a)) });
				if (a < 0.35f)
				{
					for (int f = 0; f < 2; f++)
					{
						float hq = (float)Hash01(kn, seed, 40 + f);
						float vx = (hq - 0.5f) * 120f, vz = 50f + 40f * hq;
						float zf = vz * sinceLand - 0.5f * G * sinceLand * sinceLand;
						if (zf > -1f) Add(q, QuadKind.Blob, x + vx * sinceLand, y - zf, 1.4f, 0f, 1.4f, 1.4f, lq.Core);
					}
				}
			}
		}

		private static void LandingEmitter(List<Quad> q, Design d, Stream st, Look lq, float supply, float t, float x, float y)
		{
			float P = PeriodSeconds;
			if (st.Land == Landing.Ground || (st.Land == Landing.Water && !d.InWater(x, y)))
			{
				Foot(q, st, lq, t, x, y);
				return;
			}
			float dt;
			if (lq.Theta > 0.8f)
			{
				float ph = (float)Math.Sin(2 * Math.PI * t / P * 3 + st.Sid);   // a dome that swells and slumps
				float rr = 5f + 1.2f * ph;
				Add(q, QuadKind.Blob, x, y + 1f, rr * 1.3f, 0f, rr * 0.55f, rr * 0.55f, lq.Core);
				dt = 0.8f;
			}
			else dt = 0.22f + 0.5f * lq.Theta;
			int N = Math.Max(1, (int)Math.Round(P / dt));
			dt = P / N;
			float life = 0.7f + 1.2f * lq.Theta;
			int k1 = (int)Math.Floor(t / dt), k0 = (int)Math.Floor((t - life) / dt);
			byte[] rgb = lq.Theta < 0.5f ? lq.Hi : lq.Core;
			for (int k = k0; k <= k1; k++)
			{
				float age = t - k * dt;
				if (age < 0f || age >= life) continue;
				float rr = 2f + 16f * (age / life) * (1f - 0.6f * lq.Theta);
				float al = (1f - age / life) * 140f * (0.5f + 0.5f * lq.Ripple + 0.3f * lq.Theta);
				Add(q, QuadKind.Ring, x, y, 0, 0, rr, rr * d.K, new byte[] { rgb[0], rgb[1], rgb[2], (byte)Math.Min(255f, al) });
			}
		}

		private static void Foot(List<Quad> q, Stream st, Look lq, float t, float x, float y)
		{
			float P = PeriodSeconds;
			int n = (int)(10 * (1f - lq.Theta)) + 2;
			float dt = 0.05f + 0.2f * lq.Theta;
			int N = Math.Max(1, (int)Math.Round(P / dt));
			dt = P / N;
			float life = 0.25f + 0.4f * lq.Theta;
			int k1 = (int)Math.Floor(t / dt), k0 = (int)Math.Floor((t - life) / dt);
			byte[] col = lq.Theta < 0.5f ? lq.Core : lq.Body;
			float rr = lq.PieceR * 0.8f + 0.4f;
			for (int k = k0; k <= k1; k++)
			{
				int kn = ((k % N) + N) % N;
				float age = t - k * dt;
				if (age < 0f) continue;
				for (int i = 0; i < n; i++)
				{
					float h1 = (float)Hash01(kn, st.Sid, i, 31), h2 = (float)Hash01(kn, st.Sid, i, 32);
					float vx = (h1 - 0.5f) * 2f * st.Width * 1.0f;
					float vz = 40f + 80f * h2 * (1f - lq.Theta);
					float z = vz * age - 0.5f * G * age * age;
					if (z >= -0.5f) Add(q, QuadKind.Blob, x + vx * age, y - z + 2f, rr, 0f, rr, rr, col);
				}
			}
		}

		private static void Outlet(List<Quad> q, Design d, Stream st, Look lq, float supply, float t, bool spillToDitch)
		{
			// the notch feeds a single tapering sheet, with a narrow point and splash at its foot; when a ditch lies directly
			// south (py >= 384), extend the fall cleanly across the rim into the ditch water instead of stopping short on dirt
			float zLand = spillToDitch ? Math.Min(st.ZLand, -(402f - st.Oy)) : st.ZLand;
			float end = FlightTime(0f, zLand);
			const int n = 15;
			var xs = new float[n]; var ys = new float[n]; var ws = new float[n];
			float forward = st.Vy * (float)Math.Sqrt(supply) * lq.VScale;
			float wet = 0.66f + 0.34f * Smooth(supply);
			for (int i = 0; i < n; i++)
			{
				float age = end * i / (n - 1);
				float s = t - age;
				xs[i] = st.Ox;
				ys[i] = st.Oy + forward * age * d.K + 0.5f * G * age * age;
				float down = (age / end) * (age / end);
				float variation = 1f + 0.055f * (float)Math.Sin(2 * Math.PI * s / PeriodSeconds * 18 + st.Sid);
				ws[i] = st.Width * 1.57f * wet * (1f - 0.94f * (float)Math.Pow(down, 1.23)) * variation;
			}
			RibbonRun(q, xs, ys, ws, n, lq, true);
			Foot(q, st, lq, t, xs[n - 1], ys[n - 1]);
		}

		private static float Smooth(float x)
		{
			x = Math.Max(0f, Math.Min(1f, x));
			return x * x * (3 - 2 * x);
		}

		private static float SputterGate(Stream st, Look lq, float s)
		{
			if (lq.SputterRate <= 0f) return 0f;
			float P = PeriodSeconds;
			int N = Math.Max(1, (int)Math.Round(P * lq.SputterRate));
			float slot = P / N;
			float sm = s % P;
			if (sm < 0) sm += P;
			int j = (int)Math.Floor(sm / slot);
			if (Hash01(j, st.Sid, 91) >= 0.6) return 0f;
			float t0 = j * slot + slot * 0.3f * (float)Hash01(j, st.Sid, 92);
			float dtm = sm - t0;
			return dtm > 0f && dtm < 0.12f ? 1f : 0f;
		}

		/// <summary>Tar's vile sputters: a gas pocket bursts at the spout and spits a few blobs, closed form.</summary>
		private static void Sputters(List<Quad> q, Design d, Stream st, Look lq, float supply, float maxHead, float t, int seed)
		{
			float P = PeriodSeconds;
			int N = Math.Max(1, (int)Math.Round(P * lq.SputterRate));
			float slot = P / N;
			const float life = 0.9f;
			int j0 = (int)Math.Floor((t - life - slot) / slot), j1 = (int)Math.Floor(t / slot);
			for (int j = j0; j <= j1; j++)
			{
				int jn = ((j % N) + N) % N;
				if (Hash01(jn, st.Sid, 91) >= 0.6 || supply < 0.03f) continue;
				float te = j * slot + slot * 0.3f * (float)Hash01(jn, st.Sid, 92) + 0.06f;
				float a = t - te;
				if (a < 0f || a > life) continue;
				int nb = 3 + (int)(3 * Hash01(jn, seed, 5));
				for (int b = 0; b < nb; b++)
				{
					float hb1 = (float)Hash01(jn, b, seed, 6), hb2 = (float)Hash01(jn, b, seed, 7), hb3 = (float)Hash01(jn, b, seed, 8);
					float ang = (float)(2 * Math.PI * hb1);
					float sp = 40f + 60f * hb2;
					float vx = sp * (float)Math.Cos(ang), vy = sp * (float)Math.Sin(ang), vz = 70f + 110f * hb3;
					if (st.Kind == StreamKind.Jet) vz = Math.Min(vz, HeadCap(maxHead));
					float z = vz * a - 0.5f * G * a * a;
					if (z <= (st.ZLand < 0 ? st.ZLand : -6f) - 6f) continue;
					float rr = 2f + 2.5f * hb2;
					Add(q, QuadKind.Blob, st.Ox + vx * a, st.Oy + vy * a * d.K - z, 0.001f, rr, rr, rr, lq.Body);
				}
			}
		}

		/// <summary>Very thick liquid (tar): a gob swells at the mouth, hangs, then drops down the rope. Three a loop.</summary>
		private static void Gob(List<Quad> q, Stream st, Look lq, float supply, float t)
		{
			if (supply < 0.05f) return;
			float P = PeriodSeconds, Tg = P / 3f;
			float ph = ((t + 0.37f * st.Sid * Tg) % Tg) / Tg;
			float w = st.Width * (st.Kind != StreamKind.Curtain ? lq.WidthK : 1f);
			float rr, x, y;
			if (ph < 0.78f)
			{
				rr = w * (0.45f + 0.55f * ph / 0.78f);
				x = st.Ox; y = st.Oy + rr * 0.6f;
			}
			else
			{
				float a = (ph - 0.78f) * Tg;
				rr = w * 0.95f;
				x = st.Ox + st.Vx * lq.VScale * a * 0.5f;
				y = st.Oy + 0.5f * G * a * a + rr * 0.6f;
				if (y - st.Oy > -st.ZLand) return;
			}
			Add(q, QuadKind.Blob, x, y, 0.001f, rr * 0.62f, rr * 0.5f, rr * 0.5f, lq.Core);
		}

		/// <summary>C's cascade: liquid running down the stones along a path; spray (thin) or drips (thick) off each lip.</summary>
		private static void PathStream(List<Quad> q, Design d, Stream st, Look lq, float supply, float t)
		{
			float P = PeriodSeconds;
			int m = st.Path.Length / 2;
			var cum = new float[m];
			for (int i = 1; i < m; i++)
			{
				float dx = st.Path[2 * i] - st.Path[2 * i - 2], dy = st.Path[2 * i + 1] - st.Path[2 * i - 1];
				cum[i] = cum[i - 1] + (float)Math.Sqrt(dx * dx + dy * dy);
			}
			float L = cum[m - 1];
			float speed = 150f * lq.VScale;
			float T = L / Math.Max(speed, 1e-3f);
			int n = lq.Theta < 0.3f ? 22 : 34;
			var xs = new float[n + 1]; var ys = new float[n + 1]; var ws = new float[n + 1];
			for (int i = 0; i <= n; i++)
			{
				float tau = i / (float)n, s = t - tau * T, dist = tau * L;
				int seg = 0;
				while (seg < m - 2 && cum[seg + 1] < dist) seg++;
				float u = (dist - cum[seg]) / Math.Max(cum[seg + 1] - cum[seg], 1e-6f);
				float x = st.Path[2 * seg] + (st.Path[2 * seg + 2] - st.Path[2 * seg]) * u;
				float y = st.Path[2 * seg + 1] + (st.Path[2 * seg + 3] - st.Path[2 * seg + 1]) * u;
				x += 2.6f * (float)Math.Sin(2 * Math.PI * s / P * 12 + dist * 0.15f + st.Sid * 1.7f);
				float bead = 1f + lq.Bead * (float)Math.Sin(2 * Math.PI * s / P * 12);
				float ledge = Math.Abs(st.Path[2 * seg + 3] - st.Path[2 * seg + 1]) < 9f ? 1f : 0f;
				xs[i] = x; ys[i] = y;
				ws[i] = st.Width * lq.WidthK * FlowWidth(supply) * bead * (1f + 0.5f * ledge);
			}
			RibbonRun(q, xs, ys, ws, n + 1, lq, false);
			LandingEmitter(q, d, st, lq, supply, t, xs[n], ys[n]);
			if (lq.BreakFrac > 1f) return;
			float dtp = 1f / (lq.PieceRate * 0.6f);
			int N = Math.Max(1, (int)Math.Round(P / dtp));
			dtp = P / N;
			float life = 0.35f + 0.3f * lq.Theta;
			for (int li = 1; li < m - 1; li++)
			{
				if (st.Path[2 * li + 3] - st.Path[2 * li + 1] < 9f) continue;      // a lip: the next segment falls
				float fx = st.Path[2 * li + 2], fy = st.Path[2 * li + 3];
				int k1 = (int)Math.Floor(t / dtp), k0 = (int)Math.Floor((t - life) / dtp);
				for (int k = k0; k <= k1; k++)
				{
					int kn = ((k % N) + N) % N;
					float a = t - k * dtp;
					float h1 = (float)Hash01(kn, li, 61), h2 = (float)Hash01(kn, li, 62), h3 = (float)Hash01(kn, li, 63);
					float vx = (h1 - 0.5f) * 2f * lq.Spread * 1.3f, vz = 20f + 50f * h2 * (1f - lq.Theta), vy = 20f + 20f * h3;
					float z = vz * a - 0.5f * G * a * a;
					if (supply <= 0.05f || z <= -26f) continue;
					float rr = lq.PieceR * (0.6f + 0.6f * h3);
					Add(q, QuadKind.Blob, fx + vx * a, fy + vy * a * d.K - z, rr, rr * 0.3f, rr, rr, lq.Theta < 0.5f ? lq.Core : lq.Body);
				}
			}
		}

		/// <summary>C's well: the liquid wells up as a dome whose height is the flow.</summary>
		private static void SpringDome(List<Quad> q, Design d, Look lq, float supply, float t)
		{
			float P = PeriodSeconds;
			float h = (2f + 7f * Math.Min(supply, 1f)) * lq.VScale * lq.VScale * (1f + 0.15f * (float)Math.Sin(2 * Math.PI * t / P * 24));
			Add(q, QuadKind.Blob, d.Spring[0], d.Spring[1] - h * 0.5f, d.Spring[2] * 0.75f, 0f, Math.Max(h * 0.6f, 1.5f), Math.Max(h * 0.6f, 1.5f), lq.Core);
		}

		/// <summary>Readings for the checks and the live proof: the widest ribbon of the jets, arcs, curtains and cascade (the
		/// notch spill is left out: its width is the notch's, the same for every liquid),
		/// the number of pieces, their mean half-size, strands, rings, and the mean luminance of what is drawn.</summary>
		public struct Readout
		{
			public int Ribbons, Pieces, Strands, Rings, FlightPieces;
			public float MeanPieceR, MeanFlightR, MaxRibbonW, MeanLuma, MeanAlpha, LowestRibbonY;
		}

		public static Readout Read(List<Quad> qs)
		{
			var r = new Readout { LowestRibbonY = float.MinValue };
			double luma = 0, alpha = 0, pr = 0, fr = 0;
			int all = 0;
			foreach (Quad q in qs)
			{
				all++;
				luma += (0.2126 * q.R + 0.7152 * q.G + 0.0722 * q.B) / 255.0;
				alpha += q.A / 255.0;
				switch (q.Kind)
				{
					case QuadKind.Ribbon:
						if (!q.Core) r.Ribbons++;
						if (q.From != StreamKind.Spill) r.MaxRibbonW = Math.Max(r.MaxRibbonW, Math.Max(q.W0, q.W1));
						r.LowestRibbonY = Math.Max(r.LowestRibbonY, Math.Max(q.Y0, q.Y1));
						break;
					case QuadKind.Blob:
						r.Pieces++; pr += q.W0;
						if (q.Flight) { r.FlightPieces++; fr += q.W0; }
						break;
					case QuadKind.Strand: r.Strands++; break;
					case QuadKind.Ring: r.Rings++; break;
				}
			}
			r.MeanPieceR = r.Pieces > 0 ? (float)(pr / r.Pieces) : 0f;
			r.MeanFlightR = r.FlightPieces > 0 ? (float)(fr / r.FlightPieces) : 0f;
			r.MeanLuma = all > 0 ? (float)(luma / all) : 0f;
			r.MeanAlpha = all > 0 ? (float)(alpha / all) : 0f;
			return r;
		}
	}
}
