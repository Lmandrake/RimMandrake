namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// RIMMANDRAKE_SUBMERGE_PIT_FITTINGS_BY_LEVEL: ONE rule for everything in a dug square under liquid (owner's live look
	/// 2026-11-12, SUBMERGE_PIT_FITTINGS_MATRIX_20261112: "It's as though each case is independently set in these variables,
	/// badly (major fix)"). Root cause: D:\ClaudeWork\rimmandrake\conductor\submerge_matrix_20261112\owner_look\ROOT_CAUSE.md
	/// (the offline twin of this class: model\underliquid.py there).
	///
	/// Every caller (ladders hung or lying, the ramp, gates, stakes, items, minified things, the swale, the pit's own floor
	/// and walls) asks the same two questions, at the cell's TRUE level (whole notch + part-notch, kept to quarter notches by
	/// <see cref="LevelNote"/>, no fill steps):
	///  - How much of it is under the line? <see cref="Share"/>: the liquid line climbs a thing standing on the floor by its
	///    drawn height, from its foot (owner: things "stand on their bottom"). A thing hung on the N/E/W wall spans floor to
	///    rim and is cut where that wall's own face meets the liquid (<see cref="Waterline"/>, the walls' projection).
	///    Hung south (only its top shows above the near rim) or standing on the bank: never under.
	///  - How much of the drowned part is seen? <see cref="Seen"/>, by the metres of liquid over it: clear water shows it
	///    tinted by depth ("a cut between clear water and unobscured view"), an opaque liquid (clarity 0: tar, oil, blood)
	///    hides it. Clarity is the liquid's surfaceLook.seeThrough; it sets how soon the liquid reaches its full body
	///    (<see cref="FullMetresFor"/>).
	/// Drawn: the part above the line as it is; the drowned part at alpha = Seen over the liquid's sheet (the pit floor under
	/// the body colour at 1 - Seen, RM_ExcavationWalls.SeeThrough), in up to <see cref="Bands"/> bands by depth. So a drowned
	/// thing still lets some sheeted floor through and shows less body colour than the floor around it at middle depths
	/// (RIMMANDRAKE_COVER_DROWNED_SPRITES_IN_BODY_COLOUR_NOT_FLOOR). The pit's own shade is the walls' (from the
	/// full wall depth, inside the outline only) and is seen through the liquid by the same law (owner 2026-11-12: "it should
	/// simply be transparent to them as usual. It's much more that they're only inside the pit").
	/// Retuned for RIMMANDRAKE_TUNE_WATER_CLARITY_DARKER_AND_HALF_AS_OPAQUE (owner 2026-11-12, 6:12 PM: "it becomes about
	/// twice too opaque as it should by the end. Its color should also be darkened"): a clear liquid's opacity is capped at
	/// <see cref="DeepOpacity"/>, and it is dark (<see cref="Darken"/>, now the body colour's darkness).
	/// Retuned for RIMMANDRAKE_TINT_PIT_WATER_READS_AS_WATER_NOT_MUD (owner by card 2026-11-12, "Blue that grows with
	/// depth"; 8:55 PM: "The water still does not read as water well even at 4m, looks more like faint blue mist patches. I
	/// think I asked you for too little opacity."): a gentle-start curve to <see cref="DeepOpacity"/> 0.90 at
	/// <see cref="FullMetres"/>, and the liquid drawn as ONE even sheet of its <see cref="Body"/> colour over an opaque
	/// floor (RM_ExcavationWalls.SeeThrough). Extended for
	/// RIMMANDRAKE_FIX_BIG_PIT_SCENE_BUILDINGS_STAY_DRY: installed buildings by their cover (<see cref="BuildingMetres"/>),
	/// pawns and corpses, one floor shadow (<see cref="ThingShadow"/>) and labels (<see cref="LabelAlpha"/>).
	/// Firm from the first step for RIMMANDRAKE_MOCK_FLOWWORKS_WATER_BY_DEPTH_ON_REAL_GROUND (owner 2026-11-20: "Barely reads
	/// at shallower depths ... the water should be more legible (less transparent)"): a clear liquid hides at least
	/// <see cref="ShallowOpacity"/> wherever it covers a thing. The written target, picked from offline mockups:
	/// design/concepts/FlowWorks/version/water_by_depth_target.json (selftest_flowworks_water_target.py).
	/// The offline twin is model/underliquid.py; selftest_flowworks_underliquid_parity.py keeps the two equal.
	/// Verse-free: SelfTest SubmergeDrawChecks and UnderLiquidParityChecks run this.
	/// </summary>
	public static class RM_UnderLiquid
	{
		public const float Notch = RM_Volume.MetresPerLevel;

		// drawn heights (m): how far up a thing the liquid line must climb before it is all under
		public const float StakeMetres = 1.0f;
		public const float ItemMetres = 0.3f;
		public const float MinifiedMetres = 0.75f;
		public const float SwaleMetres = 0.05f;
		public const float LyingLadderMetres = 0.1f;
		public const float CorpseMetres = 0.3f;

		/// <summary>An installed building stands max(<see cref="MinThingMetres"/>, fillPercent x this) tall: a full-cover
		/// building (fillPercent 1) is this tall, a 0.4-fill bed or table 0.8 m.</summary>
		public const float FullCoverMetres = 2.0f;
		public const float MinThingMetres = 0.3f;

		public static float BuildingMetres(float fillPercent)
		{
			float h = fillPercent * FullCoverMetres;
			return h > MinThingMetres ? h : MinThingMetres;
		}

		/// <summary>RIMMANDRAKE_REMOVE_DARK_SQUARE_AROUND_SUNK_GEYSER_UNWELCOME_BOX (owner 2026-11-12: "a strange darker square
		/// around the geyser image that isn't welcome"): a building under this fill, with no vanilla sun shadow and no
		/// shadowData, is flat (a vent, a rug) and casts no floor shadow.</summary>
		public const float FlatFillPercent = 0.2f;

		public static bool CastsFloorShadow(float fillPercent, float sunShadowHeight, bool hasShadowData)
		{
			return fillPercent >= FlatFillPercent || sunShadowHeight > 0f || hasShadowData;
		}

		/// <summary>How far in from each edge of the floor shadow (a share of its side) it takes to rise from nothing to
		/// whole: the shadow is a soft-edged pool, never a hard rectangle.</summary>
		public const float ShadowFeatherWidth = 0.25f;

		/// <summary>The floor shadow's alpha share at (u, v) across its quad, each 0..1: 0 at the edge, smoothstep to 1 at
		/// <see cref="ShadowFeatherWidth"/> in.</summary>
		public static float ShadowFeather(float u, float v)
		{
			float e = System.Math.Min(System.Math.Min(u, 1f - u), System.Math.Min(v, 1f - v));
			if (e <= 0f)
			{
				return 0f;
			}
			if (e >= ShadowFeatherWidth)
			{
				return 1f;
			}
			float x = e / ShadowFeatherWidth;
			return x * x * (3f - 2f * x);
		}

		// the experience numbers; Mod Settings write them (RimMandrakeFlowWorksSettings.PushUnderLiquid), these are the
		// shipped defaults
		public const float DefaultDeepOpacity = 0.90f;
		public const float DefaultShallowOpacity = 0.35f;
		public const float DefaultFullMetres = 4.0f;
		public const float DefaultDarken = 0.6f;
		public const float DefaultThingShadowAlpha = 0.30f;

		/// <summary>The most a clear liquid ever hides: its body at full depth (setting underLiquidDeepOpacity).</summary>
		public static float DeepOpacity = DefaultDeepOpacity;

		/// <summary>The least a clear liquid hides once it covers a thing, however shallow (setting
		/// underLiquidShallowOpacity; never more than <see cref="DeepOpacity"/>).</summary>
		public static float ShallowOpacity = DefaultShallowOpacity;

		/// <summary>The depth (m) at which fresh water reaches <see cref="DeepOpacity"/> (setting underLiquidFullMetres).</summary>
		public static float FullMetres = DefaultFullMetres;

		/// <summary>How dark a clear liquid's body colour is (setting underLiquidDarken): <see cref="Body"/>.</summary>
		public static float Darken = DefaultDarken;

		/// <summary>Fresh water's seeThrough: the liquid <see cref="FullMetres"/> is stated for.</summary>
		public const float ReferenceClarity = 0.45f;

		/// <summary>rise(x) = 1 - (1 - x)^CurvePower: gentle at first ("very transparent at first"), steps a viewer can tell
		/// apart all the way to the full depth.</summary>
		public const float CurvePower = 1.4f;

		/// <summary>A body colour is the liquid's own colour to this power (darker and more saturated), x (1 - Darken).</summary>
		public const float BodyGamma = 3.0f;

		/// <summary>The floor shadow of a thing standing in a pit, dry (setting pitThingShadowAlpha).</summary>
		public static float ThingShadowAlpha = DefaultThingShadowAlpha;

		/// <summary>A label (quality, stack count, owner) is hidden once its thing is seen less than this.</summary>
		public const float LabelHidden = 0.05f;

		/// <summary>Fresh water's LiquidDef colour: the body of a clear liquid whose own colour is not known.</summary>
		public static readonly Float3 WaterColour = new Float3(0.62f, 0.80f, 0.98f);

		/// <summary>A clear liquid's body colour, the one sheet drawn over everything it covers (floor, walls, pawns): its
		/// own colour darker and more saturated, never a pale wash (owner: "a dark colour, not pale").</summary>
		public static Float3 Body(Float3 colour)
		{
			float k = 1f - Darken;
			return new Float3(Deepen(colour.r) * k, Deepen(colour.g) * k, Deepen(colour.b) * k);
		}

		private static float Deepen(float v) => (float)System.Math.Pow(Clamp01(v), BodyGamma);

		// ── the ground and surface effects (RIMMANDRAKE_RESEARCH_FLOWWORKS_WATER_LOOK_FIRM_ALREADY_PICKED; owner card
		// 2026-11-20 evening: "Maybe dry and wet have different colors too ... Maybe more aggressive distortions on the
		// surface will make it look more like water"). A naive judge picked BLEND from offline mockups; the written target is
		// design/concepts/FlowWorks/version/water_by_depth_target.json "effects" (selftest_flowworks_water_target.py check 5).
		// The bottom distortion BLEND showed is not built: the only engine shader that moves a texture paints lava colours
		// under its tint (RM_LiquidLooks, live 2026-10-06); the drifting ripple light carries the motion (the judge's
		// fallback). Twins in model/underliquid.py.

		/// <summary>Ground under the line (the pit floor, drowned walls) is drawn under black at this alpha: wet ground is
		/// darker (value x 0.70). Setting pitWaterWetGroundEnabled.</summary>
		public const float DefaultWetDarken = 0.30f;

		/// <summary>The wet band on the ground just above the line (on the dry wall, or on the bank round a brim-full pit):
		/// this wide, black at <see cref="WetBandDarken"/> at the line fading to nothing.</summary>
		public const float WetBandCells = 0.15625f;
		public const float WetBandDarken = 0.30f;

		/// <summary>The drifting ripple light on clear water in a pit: additive, alpha <see cref="RippleAlpha"/>. Setting
		/// pitWaterRippleLight (0 = off).</summary>
		public const float DefaultRipplePeak = 0.16f;
		public const float RippleFadeMetres = 0.7f;
		/// <summary>The share of the peak that every depth keeps (owner, FlowWorks 0.2.0 walk 2026-12-12: <i>"All depths should
		/// maintain the rippling, it's beautiful."</i>). Above it the light fades with <see cref="RippleFadeMetres"/>, so the
		/// shallows still shine more; depth changes the water's colour, never whether its surface moves.</summary>
		public const float RippleDeepShare = 0.5f;
		public static readonly Float3 RippleColour = new Float3(0.78f, 0.90f, 0.96f);

		/// <summary>Setting pitWaterWetGroundEnabled (wet tint, wet band and waterline).</summary>
		public static bool WetGround = true;

		/// <summary>Setting pitWaterRippleLight.</summary>
		public static float RipplePeak = DefaultRipplePeak;

		/// <summary>The black tint over wet ground (0 with the setting off).</summary>
		public static float WetAlpha => WetGround ? DefaultWetDarken : 0f;

		/// <summary>The ripple light's alpha over water <paramref name="metresOver"/> deep: strongest in the shallows, half of
		/// that at every depth below (<see cref="RippleDeepShare"/>), 0 on a dry floor.</summary>
		public static float RippleAlpha(float metresOver)
		{
			if (!(metresOver > 0f) || !(RipplePeak > 0f))
			{
				return 0f;
			}
			return RipplePeak * (RippleDeepShare + (1f - RippleDeepShare) * (float)System.Math.Exp(-metresOver / RippleFadeMetres));
		}

		public struct Float3
		{
			public readonly float r, g, b;

			public Float3(float r, float g, float b)
			{
				this.r = r;
				this.g = g;
				this.b = b;
			}
		}

		/// <summary>The one floor shadow of a thing standing in a pit (owner 2026-11-12: shadows only inside the pit, "it
		/// should simply be transparent to them as usual"): its own alpha. It is drawn UNDER the liquid's sheet
		/// (RM_FaceMaterial.UnderSheetQueue), which hides it by the law like the floor it lies on; drawn over the liquid it was
		/// an untinted dark square under every thing. None under an opaque liquid.</summary>
		public static float ThingShadow(float clarity, float levelMetres) => levelMetres > 0f && !(clarity > 0f) ? 0f : ThingShadowAlpha;

		/// <summary>A thing's label fades with its top (<paramref name="heightMetres"/> up from the floor); 0 = hidden.</summary>
		public static float LabelAlpha(float clarity, float levelMetres, float heightMetres)
		{
			float a = Seen(clarity, levelMetres - heightMetres);
			return a < LabelHidden ? 0f : a;
		}

		/// <summary>A gate stands on the channel floor and its head clears the bank by one notch.</summary>
		public static float GateMetres(int depthNotches) => (depthNotches + 1) * Notch;

		/// <summary>RIMMANDRAKE_HIDE_WATER_OVER_EAST_WEST_SLUICE_GATE_STATION_SEVEN (owner walk 2026-11-22, station 7: "There
		/// should be no water shown over an E/W Sluice gate."): only a gate seen face-on (Rot4 North/South, its leaf spans
		/// east-west, the art's _south drawing) has its foot up the screen from the floor, so only it has the liquid's line
		/// climb it. A gate turned East/West is the art's _east side view: its sprite runs along the canal's width (bank to
		/// bank, north to south), not up from the floor, so no part of it is "under" by a cut from its foot; it draws dry.
		/// <paramref name="rotAsInt"/> is Rot4.AsInt (0 N, 1 E, 2 S, 3 W). A 1x1 door is only ever N or E (vanilla
		/// DoorUtility.DoorRotationAt); S and W are answered by the same face/side rule.</summary>
		public static bool GateShowsLiquid(int rotAsInt) => rotAsInt == 0 || rotAsInt == 2;

		public const int Bands = 4;
		public const float NoCut = -1f;

		public static float Clamp01(float v) => v <= 0f ? 0f : (v >= 1f ? 1f : v);

		/// <summary>The one see-through law: 1 above the line; 0 for an opaque liquid; else
		/// 1 - (ShallowOpacity + (DeepOpacity - ShallowOpacity) x rise(metres over / FullMetresFor(clarity))).</summary>
		public static float Seen(float clarity, float metresOver)
		{
			if (metresOver <= 0f)
			{
				return 1f;
			}
			if (!(clarity > 0f))
			{
				return 0f;
			}
			if (clarity >= 1f)
			{
				return 1f;
			}
			float shallow = ShallowOpacity < DeepOpacity ? ShallowOpacity : DeepOpacity;
			return 1f - (shallow + (DeepOpacity - shallow) * Rise(metresOver / FullMetresFor(clarity)));
		}

		/// <summary>The depth (m) at which a liquid of this clarity (0..1, exclusive) reaches <see cref="DeepOpacity"/>: fresh
		/// water at <see cref="FullMetres"/>, a murkier liquid sooner, a clearer one later.</summary>
		public static float FullMetresFor(float clarity) =>
			FullMetres * (float)(System.Math.Log(ReferenceClarity) / System.Math.Log(clarity));

		/// <summary>0 at the surface, 1 at the full depth and below: 1 - (1 - x)^CurvePower.</summary>
		public static float Rise(float x)
		{
			if (x <= 0f)
			{
				return 0f;
			}
			return x >= 1f ? 1f : 1f - (float)System.Math.Pow(1f - x, CurvePower);
		}

		/// <summary>The one cut: the share of a thing standing <paramref name="baseMetres"/> above the floor and
		/// <paramref name="heightMetres"/> tall under <paramref name="levelMetres"/> of liquid, from its foot. A thing with no
		/// height is all under once any liquid stands over its base.</summary>
		public static float Share(float levelMetres, float baseMetres, float heightMetres)
		{
			if (levelMetres <= baseMetres)
			{
				return 0f;
			}
			return heightMetres <= 0f ? 1f : Clamp01((levelMetres - baseMetres) / heightMetres);
		}

		/// <summary>The metres of liquid over the point <paramref name="at"/> of a drowned part that runs from the line at
		/// <paramref name="linePos"/> (<paramref name="lineMetres"/> under: 0 when the thing pokes out, more when all of it is
		/// under) to its foot at <paramref name="footPos"/> (<paramref name="footMetres"/> under). Straight between the two.</summary>
		public static float MetresAt(float at, float linePos, float footPos, float lineMetres, float footMetres)
		{
			float span = footPos - linePos;
			if (span == 0f)
			{
				return footMetres;
			}
			return lineMetres + (footMetres - lineMetres) * Clamp01((at - linePos) / span);
		}

		/// <summary>How much is seen of a drowned band lying <paramref name="metresOver"/> under at its middle (alpha steps of
		/// 1/<see cref="Steps"/>; 0 = not drawn).</summary>
		public static int BandAlphaStep(float clarity, float metresOver)
		{
			float a = Seen(clarity, metresOver);
			int q = (int)(a * Steps + 0.5f);
			return q < 0 ? 0 : (q > Steps ? Steps : q);
		}

		/// <summary>Bands worth drawing for a drowned part lying <paramref name="lineMetres"/>..<paramref name="footMetres"/>
		/// under: 0 for an opaque liquid (hidden), 1 when the law barely changes over it, else <see cref="Bands"/>.</summary>
		public static int BandsFor(float clarity, float lineMetres, float footMetres)
		{
			if (!(clarity > 0f))
			{
				return 0;
			}
			float top = lineMetres <= 0f ? 0.0001f : lineMetres;
			return Seen(clarity, top) - Seen(clarity, footMetres) < 0.06f ? 1 : Bands;
		}

		// ── the level ──────────────────────────────────────────────────

		/// <summary>Steps per notch the drawn level is kept to (RIMMANDRAKE_DELETE_FILL_N_ONE_WATER_NUMBER_SEVEN_FIXES, owner card
		/// 2026-11-13 "Waterline -> follow it smoothly"): 2.5 cm, under a pixel of a wall face, so the wall face, a hung ladder
		/// and the spikes are cut at the true waterline. The map mesh re-prints only when the level moves a step, so a level
		/// swinging by a few decilitres (under 500 dL a square) still never re-meshes. Was 4 (12.5 cm).</summary>
		public const int LevelSteps = 20;

		/// <summary>A true level in notches as the note everything is drawn at: 0 only when dry, at least 1 when any liquid
		/// stands; the deepest dig (RM_DigDepthMath.MaxDigCeiling) is drawn exactly (the old 255 cap drowned deep pits).</summary>
		public static int LevelNote(double levelNotches)
		{
			if (levelNotches <= 0.0) return 0;
			int cap = RM_DigDepthMath.MaxDigCeiling * LevelSteps;
			int n = levelNotches >= cap ? cap : (int)(levelNotches * LevelSteps + 0.5);
			return n < 1 ? 1 : (n > cap ? cap : n);
		}

		/// <summary>The level (notches) a note draws.</summary>
		public static float NoteLevel(int note) => note <= 0 ? 0f : (float)note / LevelSteps;

		public static float NoteMetres(int note) => NoteLevel(note) * Notch;

		// ── the walls' projection ────────────────────────────────────────

		/// <summary>How far (notches, fractional) this cell's floor sits below its neighbour's, less the liquid standing in it
		/// (RM_WallFaceMath.ExposedDrop at the true level). Never negative.</summary>
		public static float Exposed(int myDepth, int neighbourDepth, float levelNotches)
		{
			int drop = myDepth - neighbourDepth;
			if (drop <= 0) return 0f;
			float e = drop - (levelNotches < 0f ? 0f : levelNotches);
			return e < 0f ? 0f : e;
		}

		/// <summary>A face table (RM_WallFaceMath.NorthByDrop / SideByDrop) read at a fractional exposed drop: the whole-notch
		/// entries exactly, a straight line between them, the last entry past the end.</summary>
		public static float FaceAt(float[] table, float exposed)
		{
			if (exposed <= 0f) return 0f;
			int last = table.Length - 1;
			if (exposed >= last) return table[last];
			int lo = (int)exposed;
			float t = exposed - lo;
			return table[lo] + (table[lo + 1] - table[lo]) * t;
		}

		/// <summary>RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM: the stepped-pit rule is on (the mod pushes
		/// RimMandrakeFlowWorksSettings.pitSteppedReliefEnabled, default on). Off here, the Verse-free default, so every check
		/// written before the rule keeps reading today's face tables; a check of the rule sets it.</summary>
		public static bool Relief;

		/// <summary>The north face over a drop of <paramref name="exposed"/> notches: today's table, or under the stepped rule the
		/// one drop law (RM_PitLookMath.WallHeightForDrop, the size RM_PitReliefMath.PlanStep draws).</summary>
		public static float NorthFace(float exposed) => Relief ? RM_PitLookMath.WallHeightForDrop(exposed) : FaceAt(RM_WallFaceMath.NorthByDrop, exposed);

		public static float SideFace(float exposed) => Relief ? RM_PitLookMath.SideWidthForDrop(exposed) : FaceAt(RM_WallFaceMath.SideByDrop, exposed);

		/// <summary>The north face a square at depth <paramref name="d"/> shows over a neighbour at <paramref name="n"/> (notches)
		/// with <paramref name="lv"/> notches of liquid standing in it: the face over the drop from the neighbour to the waterline
		/// (the stepped rule's drop law, or today's table).</summary>
		public static float NorthFaceAt(int d, int n, float lv) => NorthFace(Exposed(d, n, lv));

		/// <summary>The side strip, as NorthFaceAt.</summary>
		public static float SideFaceAt(int d, int n, float lv) => SideFace(Exposed(d, n, lv));

		/// <summary>The cell-local waterline of a thing hung on rotation <paramref name="rot"/> (0 N, 1 E, 2 S, 3 W) over a
		/// wall of <paramref name="drop"/> notches with <paramref name="levelNotches"/> standing: exactly where the wall layer
		/// draws that face's waterline (z for N, x for E/W). NoCut when dry or hung south.</summary>
		public static float Waterline(int rot, int drop, float levelNotches)
		{
			if (levelNotches <= 0f || rot == 2) return NoCut;
			float exposed = Exposed(drop, 0, levelNotches);
			if (rot == 0) return 1f - NorthFace(exposed);
			float w = SideFace(exposed);
			return rot == 1 ? 1f - w : w;
		}

		// ── cutting a sprite ─────────────────────────────────────────────

		/// <summary>Sprite sides a cut starts from: the drowned part is the one nearest this side.</summary>
		public const int FromSouth = 0, FromWest = 1, FromNorth = 2, FromEast = 3;

		/// <summary>The side a hung thing's drowned part starts from (N: its foot is south; E: west; W: east).</summary>
		public static int HungFrom(int rot) => rot == 1 ? FromWest : (rot == 3 ? FromEast : FromSouth);

		/// <summary>The share of a sprite spanning [<paramref name="lo"/>, <paramref name="hi"/>] (cell-local, along the cut
		/// axis) below a waterline at <paramref name="cut"/>, from the low end (South/West) or the high end (North/East).</summary>
		public static float SpanShare(float lo, float hi, float cut, bool fromLow)
		{
			if (cut < 0f || hi <= lo) return 0f;
			return fromLow ? Clamp01((cut - lo) / (hi - lo)) : Clamp01((hi - cut) / (hi - lo));
		}

		/// <summary>A share as a step 0..Steps (the realtime meshes' key): 0 only when nothing is under, Steps only when all is.</summary>
		public const int Steps = 32;

		public static int Step(float share)
		{
			if (share <= 0f) return 0;
			if (share >= 1f) return Steps;
			int s = (int)(share * Steps + 0.5f);
			return s < 1 ? 1 : (s > Steps - 1 ? Steps - 1 : s);
		}

		/// <summary>Keeps the slice [<paramref name="a"/>, <paramref name="b"/>] (shares measured from side
		/// <paramref name="from"/>) of a quad given as its four corners in PrintPlane order (0 = -x-z, 1 = -x+z, 2 = +x+z,
		/// 3 = +x-z): <paramref name="uv"/> (8 floats, atlas sub-rects and flips included) and its rect, both moved in place.</summary>
		public static void Slice(int from, float a, float b, float[] uv, ref float x0, ref float z0, ref float x1, ref float z1)
		{
			a = Clamp01(a);
			b = Clamp01(b);
			float u0 = uv[0], v0 = uv[1], u1 = uv[2], v1 = uv[3], u2 = uv[4], v2 = uv[5], u3 = uv[6], v3 = uv[7];
			switch (from)
			{
				case FromSouth:
					Edge(uv, 0, u0, v0, u1, v1, a); Edge(uv, 1, u0, v0, u1, v1, b);
					Edge(uv, 3, u3, v3, u2, v2, a); Edge(uv, 2, u3, v3, u2, v2, b);
					float zs = z0, hz = z1 - z0; z0 = zs + hz * a; z1 = zs + hz * b; break;
				case FromNorth:
					Edge(uv, 1, u1, v1, u0, v0, a); Edge(uv, 0, u1, v1, u0, v0, b);
					Edge(uv, 2, u2, v2, u3, v3, a); Edge(uv, 3, u2, v2, u3, v3, b);
					float zn = z1, hn = z1 - z0; z1 = zn - hn * a; z0 = zn - hn * b; break;
				case FromWest:
					Edge(uv, 0, u0, v0, u3, v3, a); Edge(uv, 3, u0, v0, u3, v3, b);
					Edge(uv, 1, u1, v1, u2, v2, a); Edge(uv, 2, u1, v1, u2, v2, b);
					float xw = x0, hw = x1 - x0; x0 = xw + hw * a; x1 = xw + hw * b; break;
				default:
					Edge(uv, 3, u3, v3, u0, v0, a); Edge(uv, 0, u3, v3, u0, v0, b);
					Edge(uv, 2, u2, v2, u1, v1, a); Edge(uv, 1, u2, v2, u1, v1, b);
					float xe = x1, he = x1 - x0; x1 = xe - he * a; x0 = xe - he * b; break;
			}
		}

		private static void Edge(float[] uv, int corner, float us, float vs, float ue, float ve, float s)
		{
			uv[corner * 2] = us + (ue - us) * s;
			uv[corner * 2 + 1] = vs + (ve - vs) * s;
		}

		// ── covers, overlays, wall slots, plants and the rim clip (RIMMANDRAKE_PROVE_UNDER_LIQUID_LAW_LIVE,
		// RIMMANDRAKE_SINK_COOLER_ARROW_UNDER_TAR; owner 2026-11-13: "the vent looks on top of the water", "The ancient
		// shopping Cart isn't shown as under the water", "the chunks don't honor the pit") ──────────────────────────

		/// <summary>The alpha of the liquid-coloured cover drawn over a drowned part seen at <paramref name="q"/>/Steps: the
		/// part reads lerp(liquid, own, Seen), as the floor beside it does under the sheet. 0 = no cover (whole), 1 = all
		/// liquid. (A part drawn at alpha Seen over the tinted floor read q x own + (1 - q) x floor: no liquid colour on it,
		/// so a drowned thing looked laid on top of the water.)</summary>
		public static float CoverAlpha(int q) => q >= Steps ? 0f : (q <= 0 ? 1f : 1f - (float)q / Steps);

		/// <summary>How much is seen of the drowned part of a thing standing on the floor under <paramref name="levelMetres"/>
		/// of liquid (alpha steps of 1/<see cref="Steps"/>): the law at the FULL depth over the floor it stands on, as the floor
		/// and the big-pit items are seen (round 7, Conductor's ruling on the owner's "The ancient shopping Cart isn't shown as
		/// under the water": banded by the depth at each band's middle, a 1 m cooler under 1 m read 90% of dry). One step for
		/// the whole drowned part, so a thing poking out has a crisp waterline.</summary>
		public static int DrownedStep(float clarity, float levelMetres) => BandAlphaStep(clarity, levelMetres);

		/// <summary>Liquid over a thing's top (m) from which its overlay icons are hidden (owner 2026-11-13: "put the yellow
		/// power disconnect icons under the water too when the item is under water").</summary>
		public const float OverlayHideMetres = 0.5f;

		/// <summary>An overlay icon (power off, needs power, forbidden, ...) sits over its thing's middle. Its middle above the
		/// line: whole. Under it: at least its thing's tint (Seen at the full depth, <see cref="DrownedStep"/>), and hidden (0)
		/// once <see cref="OverlayHideMetres"/> of liquid stands over the thing's top, or under LabelHidden.</summary>
		public static float OverlayAlpha(float clarity, float levelMetres, float heightMetres)
		{
			if (levelMetres <= 0f || levelMetres < heightMetres * 0.5f)
			{
				return 1f;
			}
			if (levelMetres - heightMetres >= OverlayHideMetres - 1e-4f)
			{
				return 0f;
			}
			float a = Seen(clarity, levelMetres);
			return a < LabelHidden ? 0f : a;
		}

		/// <summary>The colour an overlay icon seen at <paramref name="seen"/> is multiplied by: lerp(the liquid's body colour,
		/// white, seen), so a drowned icon shifts toward the liquid as its thing does, not only fades.</summary>
		public static Float3 OverlayTint(Float3 body, float seen)
		{
			float s = Clamp01(seen);
			return new Float3(body.r + (1f - body.r) * s, body.g + (1f - body.g) * s, body.b + (1f - body.b) * s);
		}

		/// <summary>A cooler or vent stands in a wall slot: drawn as one metre high, not by its fillPercent (1 = a full wall,
		/// 2 m), so liquid over its slot covers it, arrow and icons with it.</summary>
		public const float WallSlotMetres = 1.0f;

		/// <summary>Metres a plant stands per cell of its drawn height (a 1-cell grass 1 m, a 2.5-cell tree 2.5 m); never under
		/// MinThingMetres.</summary>
		public const float PlantMetresPerCell = 1.0f;

		public static float PlantMetres(float drawHeightCells)
		{
			float m = drawHeightCells * PlantMetresPerCell;
			return m > MinThingMetres ? m : MinThingMetres;
		}

		/// <summary>Floats per vertex of a clipped polygon: world x, z, then the source quad's own s (0 at -x, 1 at +x) and t (0
		/// at -z, 1 at +z), which carry its uvs, colours and top bias.</summary>
		public const int ClipStride = 4;

		/// <summary>A convex quad cut by four half-planes has at most eight corners.</summary>
		public const int ClipMaxVerts = 8;

		private static readonly float[] clipA = new float[ClipMaxVerts * ClipStride], clipB = new float[ClipMaxVerts * ClipStride];

		/// <summary>The rim clip: a printed plane (centre, size, rotation as Printer_Plane turns it) cut to the rectangle
		/// [rx0, rx1] x [rz0, rz1] (an infinite bound is an open side). -1 = wholly inside, untouched (print it as asked); 0 =
		/// nothing left; else the corner count n (3..8) of the kept polygon, written to <paramref name="outv"/>
		/// (ClipMaxVerts x ClipStride floats) in the quad's own winding. Main thread only (shared scratch).</summary>
		public static int ClipQuad(float cx, float cz, float sx, float sz, float rotDeg, float rx0, float rz0, float rx1, float rz1,
			float[] outv)
		{
			float hx = sx * 0.5f, hz = sz * 0.5f;
			double r = -rotDeg * System.Math.PI / 180.0;
			float co = rotDeg == 0f ? 1f : (float)System.Math.Cos(r), si = rotDeg == 0f ? 0f : (float)System.Math.Sin(r);
			float[] a = clipA;
			bool inside = true;
			for (int i = 0; i < 4; i++)
			{
				float s = i < 2 ? 0f : 1f, t = i == 1 || i == 2 ? 1f : 0f;
				float lx = s == 0f ? -hx : hx, lz = t == 0f ? -hz : hz;
				float x = cx + lx * co - lz * si, z = cz + lx * si + lz * co;
				a[i * ClipStride] = x;
				a[i * ClipStride + 1] = z;
				a[i * ClipStride + 2] = s;
				a[i * ClipStride + 3] = t;
				if (x < rx0 || x > rx1 || z < rz0 || z > rz1)
				{
					inside = false;
				}
			}
			if (inside)
			{
				return -1;
			}
			int n = 4;
			float[] src = clipA, dst = clipB;
			for (int p = 0; p < 4 && n > 0; p++)
			{
				int axis = p < 2 ? 0 : 1;
				float bound = p == 0 ? rx0 : p == 1 ? rx1 : p == 2 ? rz0 : rz1;
				if (float.IsInfinity(bound))
				{
					continue;
				}
				n = ClipPlane(src, n, dst, axis, bound, p == 0 || p == 2);
				float[] sw = src;
				src = dst;
				dst = sw;
			}
			if (n < 3)
			{
				return 0;
			}
			System.Array.Copy(src, outv, n * ClipStride);
			return n;
		}

		/// <summary>One Sutherland-Hodgman pass: keeps the side of axis (0 = x, 1 = z) at or above (<paramref name="keepAbove"/>)
		/// or at or below <paramref name="bound"/>, every carried value lerped at the crossing.</summary>
		private static int ClipPlane(float[] src, int n, float[] dst, int axis, float bound, bool keepAbove)
		{
			int m = 0;
			for (int i = 0; i < n; i++)
			{
				int j = (i + 1) % n;
				float di = src[i * ClipStride + axis] - bound, dj = src[j * ClipStride + axis] - bound;
				if (!keepAbove)
				{
					di = -di;
					dj = -dj;
				}
				bool inI = di >= 0f, inJ = dj >= 0f;
				if (inI && m < ClipMaxVerts)
				{
					System.Array.Copy(src, i * ClipStride, dst, m * ClipStride, ClipStride);
					m++;
				}
				if (inI != inJ && m < ClipMaxVerts)
				{
					float f = di / (di - dj);
					for (int k = 0; k < ClipStride; k++)
					{
						float vi = src[i * ClipStride + k];
						dst[m * ClipStride + k] = vi + (src[j * ClipStride + k] - vi) * f;
					}
					dst[m * ClipStride + axis] = bound;
					m++;
				}
			}
			return m;
		}
	}
}
