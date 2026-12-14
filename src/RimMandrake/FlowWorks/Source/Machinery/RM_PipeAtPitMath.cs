using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks.Machinery
{
	// pipe_follows_pit_floor_and_wall (FlowWorks 0.2.0; design: design/concepts/FlowWorks/version/next_version/
	// pipes_at_pits_offline_study_2026-11-30.md Part 1 & model/pipes_at_pits/heightfn.py):
	// The one height function p(cell) = max(d(cell), B) for surface (B=0) and buried (B=2) rigid pipe meeting a dug canal or pit.
	// Pure: no Verse, no UnityEngine, so Source/SelfTest compiles this production file directly (PipeAtPitChecks.cs).
	// The map side (placement exception, dig survival, redraw radius, and pit-floor/riser drawing) is RM_PipeAtPit.cs.

	public enum PipePieceKind
	{
		Run = 0,
		Riser = 1,
		Span = 2,
		Earth = 3,
	}

	public enum PipeWallKind
	{
		None = 0,
		NorthFace = 1,
		SideFace = 2,
		SouthLining = 3,
		Dive = 4,
	}

	public enum PipeMarkKind
	{
		Elbow = 0,
		Collar = 1,
		Cap = 2,
		Junction = 3,
	}

	public readonly struct PipeCellInput
	{
		public readonly int X, Z, Bury;
		public PipeCellInput(int x, int z, int bury = 0) { X = x; Z = z; Bury = bury; }
	}

	public readonly struct PipePiece
	{
		public readonly PipePieceKind Kind;
		public readonly float Ax, Az, Bx, Bz;
		public readonly int H0, H1;
		public readonly int CellX, CellZ;
		public readonly PipeWallKind Wall;
		public readonly bool Seen;
		public PipePiece(PipePieceKind kind, float ax, float az, float bx, float bz, int h0, int h1,
			int cellX, int cellZ, PipeWallKind wall, bool seen)
		{
			Kind = kind; Ax = ax; Az = az; Bx = bx; Bz = bz;
			H0 = h0; H1 = h1; CellX = cellX; CellZ = cellZ; Wall = wall; Seen = seen;
		}
	}

	public readonly struct PipeMark
	{
		public readonly PipeMarkKind Kind;
		public readonly float X, Z;
		public readonly int CellX, CellZ;
		public readonly bool Hidden;
		public PipeMark(PipeMarkKind kind, float x, float z, int cellX, int cellZ, bool hidden)
		{
			Kind = kind; X = x; Z = z; CellX = cellX; CellZ = cellZ; Hidden = hidden;
		}
	}

	public sealed class PipePitLayout
	{
		public readonly List<PipePiece> Pieces = new List<PipePiece>();
		public readonly List<PipeMark> Marks = new List<PipeMark>();
		public readonly List<(int ax, int az, int bx, int bz, int len)> Spans = new List<(int, int, int, int, int)>();
		public readonly Dictionary<(int x, int z), int> CellHeight = new Dictionary<(int, int), int>();
		public readonly HashSet<(int x, int z)> SpannedCells = new HashSet<(int, int)>();
	}

	/// <summary>One printed piece of a pipe cell's picture: a segment clipped to the cell, travelling east or north, in map
	/// coordinates; Shade multiplies the pipe's colour (1 = the bank pipe's own brightness).</summary>
	public readonly struct PipeStroke
	{
		public readonly PipePieceKind Kind;
		public readonly float Ax, Az, Bx, Bz, Shade;
		public PipeStroke(PipePieceKind kind, float ax, float az, float bx, float bz, float shade)
		{
			Kind = kind; Ax = ax; Az = az; Bx = bx; Bz = bz; Shade = shade;
		}
		public float Length => (float)Math.Sqrt((Bx - Ax) * (Bx - Ax) + (Bz - Az) * (Bz - Az));
	}

	/// <summary>A seen mark (elbow, collar, cap, junction) printed as a fitting band across the pipe: its point, the axis of the
	/// pipe through it, and its shade.</summary>
	public readonly struct PipeFitting
	{
		public readonly PipeMarkKind Kind;
		public readonly float X, Z, Shade;
		public readonly bool EastWest;
		public PipeFitting(PipeMarkKind kind, float x, float z, bool eastWest, float shade)
		{
			Kind = kind; X = x; Z = z; EastWest = eastWest; Shade = shade;
		}
	}

	public static class RM_PipeAtPitMath
	{
		/// <summary>Widest straight dug gap (cells) a surface pipe crosses level bank-to-bank (study Part 1).</summary>
		public const int SpanMax = 2;

		/// <summary>Pipe ribbon girth in cell units (matches RM_PipePoleMath.SpanWidthCells).</summary>
		public const float PipeWidth = 0.14f;

		/// <summary>Chebyshev radius (cells) to re-mesh around a dug/filled cell (SpanMax + 1, measured by sweep.py).</summary>
		public const int RedrawRadius = SpanMax + 1;

		/// <summary>One height function p = max(d, B) in notches below ground.</summary>
		public static int Height(int dugNotches, int buryNotches) => RM_BuriedPipeMath.Height(dugNotches, buryNotches);

		/// <summary>Whether the pipe is drawn on the map at this square (d >= B, or buried-pipe hiding is off).</summary>
		public static bool Seen(int dugNotches, int buryNotches, bool buriedOn) => RM_BuriedPipeMath.Seen(dugNotches, buryNotches, buriedOn);

		/// <summary>Pipe darkening factor on a dug floor: darkened half as much as the floor so it never vanishes at 4+ m (study Rule 1).</summary>
		public static float DarkenFactor(int depthNotches) => 1f - 0.5f * RM_WallFaceMath.FootDarkness(depthNotches);

		/// <summary>Placement rule for line crossing when pipeFollowsPitOn is read. Rigid pipe may stand on SolidGround or Excavated
		/// when pipeFollowsPitOn is true, and is STILL refused on Cover, Deck, RopeDeck and DrawbridgeLeaf. Pipe poles still stand on
		/// solid ground only.</summary>
		public static string PlacementRefusal(LineKind kind, LineSurface surface, bool pipeFollowsPitOn)
		{
			if (pipeFollowsPitOn && kind == LineKind.RigidPipe && surface == LineSurface.Excavated)
				return null;
			return RM_LineCrossingMath.RefusalReason(kind, surface);
		}

		/// <summary>Whether a committed dig breaks a built line of this kind: rigid pipe follows the new floor instead of breaking
		/// when pipeFollowsPitOn is true; conduit, cord and pipe pole follow RM_LineDigBreakMath.</summary>
		public static bool BreaksOnDig(LineKind kind, bool pipeFollowsPitOn)
		{
			if (pipeFollowsPitOn && kind == LineKind.RigidPipe)
				return false;
			return RM_LineDigBreakMath.BreaksOnDig(kind);
		}

		/// <summary>Whether a depth change (before -> after) requires re-meshing nearby pit-following pipes.</summary>
		public static bool ShouldRedraw(int depthBefore, int depthAfter, bool pipeFollowsPitOn) =>
			pipeFollowsPitOn && depthBefore != depthAfter;

		/// <summary>Visible dry floor margins inside a dug cell (ww = west side face, ew = east side face,
		/// top = z below north face and north corner pieces, sl = south lining), read from RM_WallFaceMath.</summary>
		public static void WallArt(int d, int hn, int hs, int hw, int he, int hnw, int hne,
			out float ww, out float ew, out float top, out float sl)
		{
			if (d <= 0) { ww = 0f; ew = 0f; top = 1f; sl = 0f; return; }
			float h = d > hn ? RM_WallFaceMath.NorthFaceHeight(d - hn) : 0f;
			ww = d > hw ? RM_WallFaceMath.SideFaceWidth(d - hw) : 0f;
			ew = d > he ? RM_WallFaceMath.SideFaceWidth(d - he) : 0f;
			sl = d > hs ? RM_WallFaceMath.SouthLining(d - hs) : 0f;
			float cnw = CornerHeight(d, hn, hw, hnw);
			float cne = CornerHeight(d, hn, he, hne);
			float nMax = Math.Max(h, Math.Max(cnw, cne));
			top = 1f - nMax;
		}

		private static float CornerHeight(int d, int hn, int hsSide, int hDiag)
		{
			if (d <= hDiag || hn < d || hsSide < d) return 0f;
			return RM_WallFaceMath.NorthFaceHeight(d - hDiag);
		}

		private static int DepthAt(int w, int h, int[,] depth, int x, int z, int fallback) =>
			x >= 0 && x < w && z >= 0 && z < h ? depth[x, z] : fallback;

		/// <summary>The point the pipe passes through in cell (x, z), in global map coordinates (X east, Z north).</summary>
		public static void CellCenter(int w, int h, int[,] depth, int x, int z, int bury, bool buriedOn, out float cx, out float cz)
		{
			int d = DepthAt(w, h, depth, x, z, 0);
			if (d <= 0 || !Seen(d, bury, buriedOn))
			{
				cx = x + 0.5f;
				cz = z + 0.5f;
				return;
			}
			int hn = DepthAt(w, h, depth, x, z + 1, d);
			int hs = DepthAt(w, h, depth, x, z - 1, d);
			int hw = DepthAt(w, h, depth, x - 1, z, d);
			int he = DepthAt(w, h, depth, x + 1, z, d);
			int hnw = DepthAt(w, h, depth, x - 1, z + 1, d);
			int hne = DepthAt(w, h, depth, x + 1, z + 1, d);
			WallArt(d, hn, hs, hw, he, hnw, hne, out float ww, out float ew, out float top, out float sl);
			cx = x + (ww + 1f - ew) * 0.5f;
			cz = z + (sl + top) * 0.5f;
		}

		/// <summary>Valid centre-line band [lo, hi] on axis ('x' or 'z') inside cell (x, z), leaving half PipeWidth clearance from wall art.</summary>
		public static void Band(int w, int h, int[,] depth, int x, int z, int bury, bool buriedOn, bool xAxis, out float lo, out float hi)
		{
			float hwPipe = PipeWidth * 0.5f;
			int d = DepthAt(w, h, depth, x, z, 0);
			float a = 0f, b = 1f;
			if (d > 0 && Seen(d, bury, buriedOn))
			{
				int hn = DepthAt(w, h, depth, x, z + 1, d);
				int hs = DepthAt(w, h, depth, x, z - 1, d);
				int hw = DepthAt(w, h, depth, x - 1, z, d);
				int he = DepthAt(w, h, depth, x + 1, z, d);
				int hnw = DepthAt(w, h, depth, x - 1, z + 1, d);
				int hne = DepthAt(w, h, depth, x + 1, z + 1, d);
				WallArt(d, hn, hs, hw, he, hnw, hne, out float ww, out float ew, out float top, out float sl);
				if (xAxis) { a = ww; b = 1f - ew; }
				else { a = sl; b = top; }
			}
			float origin = xAxis ? x : z;
			lo = origin + a + hwPipe;
			hi = origin + b - hwPipe;
			if (lo > hi) { float mid = origin + (a + b) * 0.5f; lo = mid; hi = mid; }
		}

		private static void SharedBand(int w, int h, int[,] depth, (int x, int z) a, int ba, (int x, int z) b, int bb, bool buriedOn, bool xAxis, out float lo, out float hi)
		{
			Band(w, h, depth, a.x, a.z, ba, buriedOn, xAxis, out float a0, out float a1);
			Band(w, h, depth, b.x, b.z, bb, buriedOn, xAxis, out float b0, out float b1);
			lo = Math.Max(a0, b0);
			hi = Math.Min(a1, b1);
			if (lo > hi) { lo = a0; hi = a1; }
		}

		private static float FaceWidth(PipeWallKind wall, int drop)
		{
			switch (wall)
			{
				case PipeWallKind.NorthFace: return RM_WallFaceMath.NorthFaceHeight(drop);
				case PipeWallKind.SideFace: return RM_WallFaceMath.SideFaceWidth(drop);
				case PipeWallKind.SouthLining: return RM_WallFaceMath.SouthLining(drop);
				default: return 0f;
			}
		}

		/// <summary>Compute the complete pipe routing layout (floor runs, wall risers, straight spans, dive collars and marks)
		/// for a set of pipe cells over a depth grid (X east, Z north). Throws InvalidOperationException if any cell sits on a deck/cover.</summary>
		public static PipePitLayout BuildLayout(int w, int h, int[,] depth, IEnumerable<PipeCellInput> inputs,
			bool pipeFollowsPitOn = true, bool buriedOn = true,
			HashSet<(int x, int z)> decks = null, HashSet<(int x, int z)> fitted = null)
		{
			var bury = new Dictionary<(int x, int z), int>();
			foreach (PipeCellInput c in inputs)
			{
				if (decks != null && decks.Contains((c.X, c.Z)))
					throw new InvalidOperationException("Deck or cover refuses rigid pipe at (" + c.X + "," + c.Z + ").");
				bury[(c.X, c.Z)] = c.Bury;
			}

			var lay = new PipePitLayout();
			var cells = new List<(int x, int z)>(bury.Keys);
			cells.Sort((p, q) => p.x != q.x ? p.x.CompareTo(q.x) : p.z.CompareTo(q.z));

			foreach (var c in cells)
			{
				int d = DepthAt(w, h, depth, c.x, c.z, 0);
				lay.CellHeight[c] = pipeFollowsPitOn ? Height(d, bury[c]) : bury[c];
			}

			// 1. Straight spans: 1..SpanMax dug surface cells collinear between ground banks, no turn/junction/fitted/buried.
			if (pipeFollowsPitOn)
			{
				int[] dxs = { 1, 0 };
				int[] dzs = { 0, 1 };
				var doneSpan = new HashSet<(int x, int z)>();
				foreach (var c in cells)
				{
					if (doneSpan.Contains(c) || DepthAt(w, h, depth, c.x, c.z, 0) <= 0) continue;
					for (int axis = 0; axis < 2; axis++)
					{
						int dx = dxs[axis], dz = dzs[axis];
						var s = c;
						while (bury.ContainsKey((s.x - dx, s.z - dz)) && DepthAt(w, h, depth, s.x - dx, s.z - dz, 0) > 0)
							s = (s.x - dx, s.z - dz);
						var run = new List<(int x, int z)>();
						var y = s;
						while (bury.ContainsKey(y) && DepthAt(w, h, depth, y.x, y.z, 0) > 0)
						{
							run.Add(y);
							y = (y.x + dx, y.z + dz);
						}
						var bankA = (s.x - dx, s.z - dz);
						var bankB = y;
						if (!bury.ContainsKey(bankA) || !bury.ContainsKey(bankB)) continue;
						if (DepthAt(w, h, depth, bankA.Item1, bankA.Item2, 0) != 0 || DepthAt(w, h, depth, bankB.x, bankB.z, 0) != 0) continue;
						if (run.Count == 0 || run.Count > SpanMax) continue;
						if (bury[bankA] > 0 || bury[bankB] > 0) continue;
						bool ok = true;
						foreach (var t in run)
						{
							if (bury[t] > 0 || (fitted != null && fitted.Contains(t))) { ok = false; break; }
							// degree 2 collinear only
							int deg = 0;
							if (bury.ContainsKey((t.x + 1, t.z))) deg++;
							if (bury.ContainsKey((t.x - 1, t.z))) deg++;
							if (bury.ContainsKey((t.x, t.z + 1))) deg++;
							if (bury.ContainsKey((t.x, t.z - 1))) deg++;
							if (deg != 2 || !bury.ContainsKey((t.x - dx, t.z - dz)) || !bury.ContainsKey((t.x + dx, t.z + dz)))
							{ ok = false; break; }
						}
						if (!ok) continue;
						bool dup = false;
						foreach (var sp in lay.Spans)
							if (sp.ax == bankA.Item1 && sp.az == bankA.Item2 && sp.bx == bankB.x && sp.bz == bankB.z) { dup = true; break; }
						if (dup) continue;
						lay.Spans.Add((bankA.Item1, bankA.Item2, bankB.x, bankB.z, run.Count));
						CellCenter(w, h, depth, bankA.Item1, bankA.Item2, 0, buriedOn, out float ax, out float az);
						CellCenter(w, h, depth, bankB.x, bankB.z, 0, buriedOn, out float bx, out float bz);
						lay.Pieces.Add(new PipePiece(PipePieceKind.Span, ax, az, bx, bz, 0, 0, bankA.Item1, bankA.Item2, PipeWallKind.None, true));
						foreach (var t in run) { doneSpan.Add(t); lay.SpannedCells.Add(t); lay.CellHeight[t] = 0; }
					}
				}
			}

			// 2. Cardinal edge pieces between adjacent pipe cells not inside a span.
			foreach (var a in cells)
			{
				if (lay.SpannedCells.Contains(a)) continue;
				for (int dir = 0; dir < 2; dir++)
				{
					var b = dir == 0 ? (a.x + 1, a.z) : (a.x, a.z + 1);
					if (!bury.ContainsKey(b) || lay.SpannedCells.Contains(b)) continue;
					EmitEdge(w, h, depth, a, b, bury[a], bury[b], pipeFollowsPitOn, buriedOn, lay);
				}
			}

			// 3. Caps and junctions.
			foreach (var c in cells)
			{
				if (lay.SpannedCells.Contains(c)) continue;
				int deg = 0;
				if (bury.ContainsKey((c.x + 1, c.z))) deg++;
				if (bury.ContainsKey((c.x - 1, c.z))) deg++;
				if (bury.ContainsKey((c.x, c.z + 1))) deg++;
				if (bury.ContainsKey((c.x, c.z - 1))) deg++;
				int d = DepthAt(w, h, depth, c.x, c.z, 0);
				bool vis = Seen(d, bury[c], buriedOn);
				CellCenter(w, h, depth, c.x, c.z, bury[c], buriedOn, out float cx, out float cz);
				int ph = lay.CellHeight[c];
				if (deg == 0)
				{
					Band(w, h, depth, c.x, c.z, bury[c], buriedOn, true, out float lo, out float hi);
					float x0 = Math.Max(lo, cx - 0.15f), x1 = Math.Min(hi, cx + 0.15f);
					lay.Pieces.Add(new PipePiece(vis ? PipePieceKind.Run : PipePieceKind.Earth, x0, cz, x1, cz, ph, ph, c.x, c.z, PipeWallKind.None, vis));
					lay.Marks.Add(new PipeMark(PipeMarkKind.Cap, x0, cz, c.x, c.z, !vis));
					lay.Marks.Add(new PipeMark(PipeMarkKind.Cap, x1, cz, c.x, c.z, !vis));
				}
				else if (deg == 1)
				{
					lay.Marks.Add(new PipeMark(PipeMarkKind.Cap, cx, cz, c.x, c.z, !vis));
				}
				else if (deg >= 3)
				{
					lay.Marks.Add(new PipeMark(PipeMarkKind.Junction, cx, cz, c.x, c.z, !vis));
				}
			}
			return lay;
		}

		private static void EmitEdge(int w, int h, int[,] depth, (int x, int z) a, (int x, int z) b, int ba, int bb,
			bool pipeFollowsPitOn, bool buriedOn, PipePitLayout lay)
		{
			int da = DepthAt(w, h, depth, a.x, a.z, 0);
			int db = DepthAt(w, h, depth, b.x, b.z, 0);
			int pa = pipeFollowsPitOn ? Height(da, ba) : ba;
			int pb = pipeFollowsPitOn ? Height(db, bb) : bb;
			bool sa = Seen(da, ba, buriedOn);
			bool sb = Seen(db, bb, buriedOn);
			CellCenter(w, h, depth, a.x, a.z, ba, buriedOn, out float cax, out float caz);
			CellCenter(w, h, depth, b.x, b.z, bb, buriedOn, out float cbx, out float cbz);

			if (pa == pb && sa == sb)
			{
				bool sameX = a.x == b.x;
				float caCoord = sameX ? cax : caz;
				float cbCoord = sameX ? cbx : cbz;
				PipePieceKind k = sa ? PipePieceKind.Run : PipePieceKind.Earth;
				if (Math.Abs(caCoord - cbCoord) < 1e-5f)
				{
					lay.Pieces.Add(new PipePiece(k, cax, caz, cbx, cbz, pa, pb, a.x, a.z, PipeWallKind.None, sa));
					return;
				}
				SharedBand(w, h, depth, a, ba, b, bb, buriedOn, sameX, out float lo, out float hi);
				float q = Math.Min(Math.Max((caCoord + cbCoord) * 0.5f, lo), hi);
				float ex = sameX ? q : Math.Max(a.x, b.x);
				float ez = sameX ? Math.Max(a.z, b.z) : q;
				lay.Pieces.Add(new PipePiece(k, cax, caz, ex, ez, pa, pa, a.x, a.z, PipeWallKind.None, sa));
				lay.Pieces.Add(new PipePiece(k, ex, ez, cbx, cbz, pa, pa, b.x, b.z, PipeWallKind.None, sa));
				return;
			}

			if (pa == pb)
			{
				// Same height, one buried and one exposed (d == B): earth through wall, collar at foot, run on floor.
				var hid = !sa ? a : b;
				var vis = sa ? a : b;
				float hx = !sa ? cax : cbx, hz = !sa ? caz : cbz;
				float vx = sa ? cax : cbx, vz = sa ? caz : cbz;
				EdgeWall(w, h, depth, hid, vis, vx, vz, out float ex, out float ez, out float ix, out float iz, out PipeWallKind wall);
				lay.Pieces.Add(new PipePiece(PipePieceKind.Earth, hx, hz, ex, ez, pa, pa, hid.x, hid.z, PipeWallKind.None, false));
				if (Math.Abs(ix - ex) > 1e-5f || Math.Abs(iz - ez) > 1e-5f)
					lay.Pieces.Add(new PipePiece(PipePieceKind.Earth, ex, ez, ix, iz, pa, pa, vis.x, vis.z, wall, false));
				lay.Marks.Add(new PipeMark(PipeMarkKind.Collar, ix, iz, vis.x, vis.z, false));
				lay.Pieces.Add(new PipePiece(PipePieceKind.Run, ix, iz, vx, vz, pa, pa, vis.x, vis.z, PipeWallKind.None, true));
				return;
			}

			// Different heights: sh = shallower pipe height, dp = deeper pipe height.
			bool aSh = pa < pb;
			var sh = aSh ? a : b;
			var dp = aSh ? b : a;
			int bsh = aSh ? ba : bb, bdp = aSh ? bb : ba;
			int dsh = aSh ? da : db, ddp = aSh ? db : da;
			int psh = aSh ? pa : pb, pdp = aSh ? pb : pa;
			bool ssh = aSh ? sa : sb, sdp = aSh ? sb : sa;
			float cshx = aSh ? cax : cbx, cshz = aSh ? caz : cbz;
			float cdpx = aSh ? cbx : cax, cdpz = aSh ? cbz : caz;

			if (ssh && !sdp && dsh > ddp)
			{
				// Floor pipe diving into a buried pipe under a shallower cell: collar at floor's own wall foot.
				EdgeWall(w, h, depth, dp, sh, cshx, cshz, out float ex, out float ez, out float ix, out float iz, out PipeWallKind _);
				lay.Pieces.Add(new PipePiece(PipePieceKind.Run, cshx, cshz, ix, iz, psh, psh, sh.x, sh.z, PipeWallKind.None, true));
				lay.Marks.Add(new PipeMark(PipeMarkKind.Collar, ix, iz, sh.x, sh.z, false));
				lay.Pieces.Add(new PipePiece(PipePieceKind.Riser, ix, iz, ix, iz, psh, pdp, sh.x, sh.z, PipeWallKind.Dive, false));
				lay.Pieces.Add(new PipePiece(PipePieceKind.Earth, ix, iz, ex, ez, pdp, pdp, sh.x, sh.z, PipeWallKind.None, false));
				lay.Pieces.Add(new PipePiece(PipePieceKind.Earth, ex, ez, cdpx, cdpz, pdp, pdp, dp.x, dp.z, PipeWallKind.None, false));
				return;
			}

			int dx = dp.x - sh.x;
			int dz = dp.z - sh.z; // +1 means dp is NORTH of sh; -1 means dp is SOUTH of sh
			float edgeX, edgeZ;
			if (dz != 0)
			{
				SharedBand(w, h, depth, sh, bsh, dp, bdp, buriedOn, true, out float lo, out float hi);
				edgeX = Math.Min(Math.Max(cdpx, lo), hi);
				edgeZ = Math.Max(sh.z, dp.z);
			}
			else
			{
				SharedBand(w, h, depth, sh, bsh, dp, bdp, buriedOn, false, out float lo, out float hi);
				edgeX = Math.Max(sh.x, dp.x);
				edgeZ = Math.Min(Math.Max(cdpz, lo), hi);
			}

			float width = 0f;
			PipeWallKind wk = PipeWallKind.Dive;
			if (sdp && ddp > dsh)
			{
				int hn = DepthAt(w, h, depth, dp.x, dp.z + 1, ddp);
				int hs = DepthAt(w, h, depth, dp.x, dp.z - 1, ddp);
				int hw = DepthAt(w, h, depth, dp.x - 1, dp.z, ddp);
				int he = DepthAt(w, h, depth, dp.x + 1, dp.z, ddp);
				int hnw = DepthAt(w, h, depth, dp.x - 1, dp.z + 1, ddp);
				int hne = DepthAt(w, h, depth, dp.x + 1, dp.z + 1, ddp);
				WallArt(ddp, hn, hs, hw, he, hnw, hne, out float ww, out float ew, out float top, out float sl);
				if (dz == -1) { width = 1f - top; wk = PipeWallKind.NorthFace; }      // dp south of sh -> dp's north face
				else if (dz == 1) { width = sl; wk = PipeWallKind.SouthLining; }      // dp north of sh -> dp's south lining
				else if (dx == 1) { width = ww; wk = PipeWallKind.SideFace; }         // dp east of sh -> dp's west side face
				else { width = ew; wk = PipeWallKind.SideFace; }                      // dp west of sh -> dp's east side face
			}
			float stepX = dx * width;
			float stepZ = dz * width;
			float innerX = edgeX + stepX;
			float innerZ = edgeZ + stepZ;

			lay.Pieces.Add(new PipePiece(ssh ? PipePieceKind.Run : PipePieceKind.Earth, cshx, cshz, edgeX, edgeZ, psh, psh, sh.x, sh.z, PipeWallKind.None, ssh));
			if (wk == PipeWallKind.Dive)
			{
				lay.Marks.Add(new PipeMark(PipeMarkKind.Collar, edgeX, edgeZ, dp.x, dp.z, false));
				lay.Pieces.Add(new PipePiece(PipePieceKind.Riser, edgeX, edgeZ, edgeX, edgeZ, psh, pdp, dp.x, dp.z, PipeWallKind.Dive, false));
			}
			else
			{
				float t0 = 0f;
				if (psh > dsh && ddp > dsh)
				{
					float spanFace = FaceWidth(wk, ddp - dsh);
					t0 = spanFace > 0f ? FaceWidth(wk, psh - dsh) / spanFace : 0f;
				}
				float startX = edgeX + stepX * t0;
				float startZ = edgeZ + stepZ * t0;
				if (t0 > 0f)
				{
					lay.Pieces.Add(new PipePiece(PipePieceKind.Earth, edgeX, edgeZ, startX, startZ, dsh, psh, dp.x, dp.z, wk, false));
					lay.Marks.Add(new PipeMark(PipeMarkKind.Collar, startX, startZ, dp.x, dp.z, false));
				}
				lay.Pieces.Add(new PipePiece(PipePieceKind.Riser, startX, startZ, innerX, innerZ, psh, pdp, dp.x, dp.z, wk, true));
				lay.Marks.Add(new PipeMark(PipeMarkKind.Elbow, startX, startZ, dp.x, dp.z, false));
				lay.Marks.Add(new PipeMark(PipeMarkKind.Elbow, innerX, innerZ, dp.x, dp.z, false));
			}
			lay.Pieces.Add(new PipePiece(sdp ? PipePieceKind.Run : PipePieceKind.Earth, innerX, innerZ, cdpx, cdpz, pdp, pdp, dp.x, dp.z, PipeWallKind.None, sdp));
		}

		// ---- The picture of one pipe cell (station 91 refusal: the layout was computed but never printed) ----

		/// <summary>Riser strokes are printed in this many steps, each shaded at its own height, so the climb reads as a wall.</summary>
		public const int RiserSteps = 3;

		/// <summary>A fitting's shade against the pipe's at its point: a subtly darker collar reads as a joint without going flat black.</summary>
		public const float FittingShade = 0.84f;

		/// <summary>The pipe's shade at a height in notches below ground: 1 on the ground, DarkenFactor on a dug floor.</summary>
		public static float ShadeAt(float heightNotches)
		{
			if (heightNotches <= 0f) return 1f;
			int lo = (int)Math.Floor(heightNotches);
			float f = heightNotches - lo;
			float a = lo <= 0 ? 1f : DarkenFactor(lo);
			return f < 1e-6f ? a : a + (DarkenFactor(lo + 1) - a) * f;
		}

		/// <summary>Whether the pipe cell (x, z) prints its part of the layout instead of the flat linked atlas: with the follow
		/// switch on, a pipe cell that is dug, or a pipe cell beside a dug pipe cell (it carries the run to the wall's edge, which
		/// may sit off its centre line). Every other cell keeps today's atlas.</summary>
		public static bool LeavesAtlas(int w, int h, int[,] depth, PipePitLayout lay, int x, int z, bool pipeFollowsPitOn)
		{
			if (!pipeFollowsPitOn || lay == null || !lay.CellHeight.ContainsKey((x, z))) return false;
			if (DepthAt(w, h, depth, x, z, 0) > 0) return true;
			int[] dxs = { 1, -1, 0, 0 };
			int[] dzs = { 0, 0, 1, -1 };
			for (int i = 0; i < 4; i++)
			{
				int nx = x + dxs[i], nz = z + dzs[i];
				if (lay.CellHeight.ContainsKey((nx, nz)) && DepthAt(w, h, depth, nx, nz, 0) > 0) return true;
			}
			return false;
		}

		/// <summary>The seen layout pieces that pass through cell (x, z), each clipped to the cell's square (the study's "print per
		/// cell: a piece is split at cell boundaries"), travelling east or north. A run is shaded at its height, a span at 1, a
		/// riser in RiserSteps steps from its top height to its foot height; earth pieces are not drawn.</summary>
		public static List<PipeStroke> CellStrokes(PipePitLayout lay, int x, int z)
		{
			var outList = new List<PipeStroke>();
			if (lay == null) return outList;
			foreach (PipePiece p in lay.Pieces)
			{
				if (!p.Seen || p.Kind == PipePieceKind.Earth) continue;
				int steps = p.Kind == PipePieceKind.Riser ? RiserSteps : 1;
				for (int i = 0; i < steps; i++)
				{
					float f0 = (float)i / steps, f1 = (float)(i + 1) / steps;
					float ax = p.Ax + (p.Bx - p.Ax) * f0, az = p.Az + (p.Bz - p.Az) * f0;
					float bx = p.Ax + (p.Bx - p.Ax) * f1, bz = p.Az + (p.Bz - p.Az) * f1;
					if (!Clip(x, z, ref ax, ref az, ref bx, ref bz)) continue;
					float shade;
					if (p.Kind == PipePieceKind.Span) shade = 1f;
					else if (p.Kind == PipePieceKind.Riser) shade = ShadeAt(p.H0 + (p.H1 - p.H0) * (f0 + f1) * 0.5f);
					else shade = ShadeAt(p.H0);
					// travel east or north, so the tile's north rim stays on the north (west for a north-south run)
					if (bx < ax - 1e-6f || (Math.Abs(bx - ax) <= 1e-6f && bz < az))
					{
						float tx = ax, tz = az; ax = bx; az = bz; bx = tx; bz = tz;
					}
					outList.Add(new PipeStroke(p.Kind, ax, az, bx, bz, shade));
				}
			}
			return outList;
		}

		/// <summary>The seen marks inside cell (x, z) as fittings: the axis is the pipe's through the mark (a seen piece ending
		/// there), the shade FittingShade times the pipe's shade at the mark.</summary>
		public static List<PipeFitting> CellFittings(PipePitLayout lay, int x, int z)
		{
			var outList = new List<PipeFitting>();
			if (lay == null) return outList;
			foreach (PipeMark m in lay.Marks)
			{
				if (m.Hidden) continue;
				if (m.X < x - 1e-4f || m.X > x + 1 + 1e-4f || m.Z < z - 1e-4f || m.Z > z + 1 + 1e-4f) continue;
				// a mark on a cell boundary is printed by the cell that owns it (its CellX, CellZ), never twice
				if ((m.X <= x + 1e-4f || m.X >= x + 1 - 1e-4f || m.Z <= z + 1e-4f || m.Z >= z + 1 - 1e-4f) && (m.CellX != x || m.CellZ != z)) continue;
				bool ew = true;
				float h = 0f;
				bool found = false;
				foreach (PipePiece p in lay.Pieces)
				{
					if (!p.Seen) continue;
					bool atA = Math.Abs(p.Ax - m.X) < 1e-4f && Math.Abs(p.Az - m.Z) < 1e-4f;
					bool atB = Math.Abs(p.Bx - m.X) < 1e-4f && Math.Abs(p.Bz - m.Z) < 1e-4f;
					if (!atA && !atB) continue;
					if (Math.Abs(p.Bx - p.Ax) < 1e-6f && Math.Abs(p.Bz - p.Az) < 1e-6f) continue;
					ew = Math.Abs(p.Bx - p.Ax) >= Math.Abs(p.Bz - p.Az);
					h = atA ? p.H0 : p.H1;
					found = true;
					if (p.Kind != PipePieceKind.Riser) break;   // prefer the run's height (the elbow sits on the floor or the bank)
				}
				if (!found) h = lay.CellHeight.TryGetValue((m.CellX, m.CellZ), out int ch) ? ch : 0;
				outList.Add(new PipeFitting(m.Kind, m.X, m.Z, ew, FittingShade * ShadeAt(h)));
			}
			return outList;
		}

		/// <summary>Liang-Barsky: clip the segment to the square [x, x+1] x [z, z+1]; false when nothing of length remains.</summary>
		private static bool Clip(int x, int z, ref float ax, ref float az, ref float bx, ref float bz)
		{
			float dx = bx - ax, dz = bz - az;
			float t0 = 0f, t1 = 1f;
			float[] p = { -dx, dx, -dz, dz };
			float[] q = { ax - x, x + 1 - ax, az - z, z + 1 - az };
			for (int i = 0; i < 4; i++)
			{
				if (Math.Abs(p[i]) < 1e-9f)
				{
					if (q[i] < -1e-5f) return false;
					continue;
				}
				float r = q[i] / p[i];
				if (p[i] < 0f) { if (r > t1) return false; if (r > t0) t0 = r; }
				else { if (r < t0) return false; if (r < t1) t1 = r; }
			}
			if (t1 - t0 <= 1e-6f) return false;
			float nax = ax + dx * t0, naz = az + dz * t0, nbx = ax + dx * t1, nbz = az + dz * t1;
			if (Math.Abs(nbx - nax) + Math.Abs(nbz - naz) < 1e-5f) return false;
			ax = nax; az = naz; bx = nbx; bz = nbz;
			return true;
		}

		private static void EdgeWall(int w, int h, int[,] depth, (int x, int z) sh, (int x, int z) dp, float cdpx, float cdpz,
			out float edgeX, out float edgeZ, out float innerX, out float innerZ, out PipeWallKind wk)
		{
			int dx = dp.x - sh.x, dz = dp.z - sh.z;
			edgeX = dz != 0 ? cdpx : Math.Max(sh.x, dp.x);
			edgeZ = dz != 0 ? Math.Max(sh.z, dp.z) : cdpz;
			float width = 0f;
			wk = PipeWallKind.None;
			int ddp = DepthAt(w, h, depth, dp.x, dp.z, 0);
			int dsh = DepthAt(w, h, depth, sh.x, sh.z, 0);
			if (ddp > dsh)
			{
				int hn = DepthAt(w, h, depth, dp.x, dp.z + 1, ddp);
				int hs = DepthAt(w, h, depth, dp.x, dp.z - 1, ddp);
				int hw = DepthAt(w, h, depth, dp.x - 1, dp.z, ddp);
				int he = DepthAt(w, h, depth, dp.x + 1, dp.z, ddp);
				int hnw = DepthAt(w, h, depth, dp.x - 1, dp.z + 1, ddp);
				int hne = DepthAt(w, h, depth, dp.x + 1, dp.z + 1, ddp);
				WallArt(ddp, hn, hs, hw, he, hnw, hne, out float ww, out float ew, out float top, out float sl);
				if (dz == -1) { width = 1f - top; wk = PipeWallKind.NorthFace; }
				else if (dz == 1) { width = sl; wk = PipeWallKind.SouthLining; }
				else if (dx == 1) { width = ww; wk = PipeWallKind.SideFace; }
				else { width = ew; wk = PipeWallKind.SideFace; }
			}
			innerX = edgeX + dx * width;
			innerZ = edgeZ + dz * width;
		}
	}
}
