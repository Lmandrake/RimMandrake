namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// SUPERDEEP_PRISON_ROOM_1 — the Verse-free half of "an enclosed superdeep area is a room".
	/// Selftested (SelfTest/Program.cs). The Harmony seams live in Superdeep/RM_PitRooms.cs.
	///
	/// LAW 2 exception [D] (owner, 2026-09-17, by card): depth may bound a ROOM. Since the relative rules a pit room is a
	/// person-band pocket whose floor is at least the room depth (RM_PitRooms.IsPitCell). PIT_ROOM_TUNE_TALL_FOLK_DIG_DEEPER
	/// (owner card 2026-10-18): that depth is 3.0 m for a person, scaled by body height — <i>"deep enough that an athletic
	/// human could not reasonably raise their arms over their head and jump a little to grab the edge, then scramble up"</i>.
	/// </summary>
	public static class RM_PitRoomMath
	{
		/// <summary>Two cells (or regions, or districts) may share a room only on the same side
		/// of the pit wall: both superdeep or both not.</summary>
		public static bool SameSide(bool aPit, bool bPit)
		{
			return aPit == bPit;
		}

		/// <summary>How a warden job is served from the lip instead of from inside the pit.</summary>
		public enum LipKind
		{
			/// <summary>Not a lip-served job: vanilla pathing, untouched.</summary>
			None,
			/// <summary>Needs to touch the target (tend, capture down): a lip cell 8-adjacent.</summary>
			Touch,
			/// <summary>A social interaction (recruit, convert, enslave, reduce will, interrogate):
			/// vanilla's own rule is within 6 cells with line of sight, so any such lip cell.</summary>
			Interact,
			/// <summary>Food delivery: the food is dropped down onto its cell from an 8-adjacent lip.</summary>
			Drop,
		}

		/// <summary>Vanilla 1.6 JobDef names (Core / Ideology / Anomaly Jobs_Work.xml).</summary>
		public static LipKind KindOf(string jobDefName)
		{
			switch (jobDefName)
			{
				case "TendPatient":
				case "FeedPatient":
				case "RM_CaptureDown":
					return LipKind.Touch;
				case "PrisonerAttemptRecruit":
				case "PrisonerConvert":
				case "PrisonerEnslave":
				case "PrisonerReduceWill":
				case "PrisonerInterrogateIdentity":
					return LipKind.Interact;
				case "DeliverFood":
					return LipKind.Drop;
				default:
					return LipKind.None;
			}
		}

		/// <summary>The radius a lip cell may be from the target cell for this kind.
		/// 1.5 = the 8 neighbours; 6 = vanilla's SocialInteractionUtility range.</summary>
		public static float RadiusFor(LipKind kind)
		{
			return kind == LipKind.Interact ? 6f : kind == LipKind.None ? 0f : 1.5f;
		}

		/// <summary>A lip cell: NOT superdeep (so nobody ever stands in the pit to do the job),
		/// standable, within the radius.</summary>
		public static bool LipCandidate(bool cellIsSuperdeep, bool standable, float distToTarget, float radius)
		{
			return !cellIsSuperdeep && standable && distToTarget <= radius;
		}

		public enum CaptureDownVerdict
		{
			Allowed,
			SettingOff,
			NotAPerson,
			OwnSide,
			AlreadyPrisoner,
			NotHeld,
			NotPrison,
		}

		/// <summary>
		/// "Capture down" (owner, 2026-09-17: <i>"easy prisoner capture once they're in the pit, and no
		/// you don't have to go down and enter the room to capture them"</i>). Only a person the pit
		/// actually HOLDS (owner Q4 width rule — a creature too wide for its pit is not trapped, so it is
		/// not offered), and only into an enclosed pit room. The drained hole itself is the prison
		/// (owner card 2026-11-05, drained_hole_is_a_prison); no bed is required.
		/// </summary>
		public static CaptureDownVerdict CaptureDown(bool settingOn, bool humanlike, bool ownSide,
			bool alreadyPrisoner, bool held, bool roomIsPrison)
		{
			if (!settingOn) return CaptureDownVerdict.SettingOff;
			if (!humanlike) return CaptureDownVerdict.NotAPerson;
			if (ownSide) return CaptureDownVerdict.OwnSide;
			if (alreadyPrisoner) return CaptureDownVerdict.AlreadyPrisoner;
			if (!held) return CaptureDownVerdict.NotHeld;
			if (!roomIsPrison) return CaptureDownVerdict.NotPrison;
			return CaptureDownVerdict.Allowed;
		}

		/// <summary>PIT_ROOM_TUNE_TALL_FOLK_DIG_DEEPER (owner card 2026-10-18): a pit room's floor is 3.0 m down for a person
		/// (a 1.75 m human's reach overhead, about 2.2 m, plus a small jump). The Mod Setting pitRoomMinDepthMetres is this
		/// person figure; 0 = any depth.</summary>
		public const float DefaultRoomDepthMetres = 3.0f;

		/// <summary>The person the room depth is stated for: RM_RelativeRulesMath.HeightByBand[2].</summary>
		public const float ReferenceHeightMetres = 1.75f;

		/// <summary>The room depth for a creature of this height: the person figure scaled by height / 1.75 m (a 0.5 m creature
		/// needs about 0.86 m, a 3.5 m one 6 m). A non-positive person figure means any depth (0).</summary>
		public static float RoomDepthMetresFor(float personMetres, float heightMetres)
		{
			if (!(personMetres > 0f))
			{
				return 0f;
			}
			if (!(heightMetres > 0f) || float.IsInfinity(heightMetres))
			{
				heightMetres = ReferenceHeightMetres;
			}
			return personMetres * heightMetres / ReferenceHeightMetres;
		}

		/// <summary>Is a floor this deep a pit room for this creature (it cannot reach up, jump and scramble out)?</summary>
		public static bool DeepEnoughFor(float floorMetres, float personMetres, float heightMetres)
		{
			return floorMetres + 1e-4f >= RoomDepthMetresFor(personMetres, heightMetres);
		}

		/// <summary>PIT_ALERT_BUILD_RED_MEANS_HELP (owner card Q12, 2026-10-18): the red "colonist stuck in a pit" alert names a
		/// free colonist the pit holds who cannot reach food or a bed (only the needs it has count).</summary>
		public static bool StuckAlert(bool settingOn, bool freeColonist, bool held, bool needsFood, bool foodReachable,
			bool needsRest, bool bedReachable)
		{
			return settingOn && freeColonist && held && ((needsFood && !foodReachable) || (needsRest && !bedReachable));
		}

		/// <summary>RIMMANDRAKE_WARN_WHEN_RAIN_IS_FILLING_AN_OCCUPIED_PIT_KEEP_THE_FLOOD (his card 2026-11-23, "Keep it, add a
		/// warning"): the red "pit filling with rain" alert names a pawn of ours down a pit it will not leave by itself, under
		/// open sky, while it rains and the liquid at its square is rising. Rain keeps filling the pit (physics stays); the
		/// alert gives the player the time to act. A roofed, drained (not rising) or empty pit raises nothing.</summary>
		public static bool RainFillAlert(bool settingOn, bool rainFillsPits, bool ours, bool inPit, bool stays, bool roofed,
			bool raining, bool rising)
		{
			return settingOn && rainFillsPits && ours && inPit && stays && !roofed && raining && rising;
		}

		/// <summary>The rain alert's "of ours": a player pawn (colonist or animal), a prisoner or a slave of the colony.</summary>
		public static bool RainOurs(bool playerFaction, bool prisonerOfColony, bool slaveOfColony)
		{
			return playerFaction || prisonerOfColony || slaveOfColony;
		}

		/// <summary>The rain alert's "will not leave by itself": downed, a prisoner, or held by the pit (with the cliff mask on,
		/// no way out of its pocket; else the pit's hold).</summary>
		public static bool RainStays(bool downed, bool prisoner, bool cliffMaskOn, bool noWayOut, bool held)
		{
			return downed || prisoner || (cliffMaskOn ? noWayOut : held);
		}

		/// <summary>The rain alert's "under open sky" is the pit's, not the pawn's square: rain on any open square of the pit
		/// flows to the pawn (still water has one surface). True when a square of the pit joined to (x, z) by side steps over
		/// pit squares is unroofed. Walks only the pit, and stops at the first open square.</summary>
		public static bool PitOpenToSky(int x, int z, int width, int height, System.Func<int, int, bool> inPit,
			System.Func<int, int, bool> roofed)
		{
			if (x < 0 || z < 0 || x >= width || z >= height || !inPit(x, z))
			{
				return false;
			}
			var seen = new System.Collections.Generic.HashSet<int> { z * width + x };
			var todo = new System.Collections.Generic.Queue<int>();
			todo.Enqueue(z * width + x);
			while (todo.Count > 0)
			{
				int i = todo.Dequeue();
				int cx = i % width, cz = i / width;
				if (!roofed(cx, cz))
				{
					return true;
				}
				for (int k = 0; k < 4; k++)
				{
					int nx = cx + (k == 0 ? 1 : k == 1 ? -1 : 0), nz = cz + (k == 2 ? 1 : k == 3 ? -1 : 0);
					if (nx < 0 || nz < 0 || nx >= width || nz >= height || !seen.Add(nz * width + nx) || !inPit(nx, nz))
					{
						continue;
					}
					todo.Enqueue(nz * width + nx);
				}
			}
			return false;
		}

		/// <summary>Is a rise seen <paramref name="ticksSinceRise"/> ago still news? Rain lands whole notches, at most one a
		/// pulse and at the default about one every hundred pulses (the remainder carries, RM_MapComponent_Excavation
		/// .RainLevelsNow), so a rise counts for two notch intervals at today's rain plus one look of the alert.
		/// int.MaxValue = never rose; a negative age (a load) is not rising.</summary>
		public static bool RainRising(int ticksSinceRise, int ticksPerNotch, int recheckTicks)
		{
			long window = 2L * ticksPerNotch + recheckTicks;
			return ticksSinceRise >= 0 && ticksSinceRise <= window;
		}

		/// <summary>Ticks between two notches of rain on an open square: a notch is due when the per-pulse remainder
		/// (rainRate x fillPerPulse) reaches 1, never sooner than one pulse. No rain: int.MaxValue / 4 (no window to speak of,
		/// and 2x it cannot overflow).</summary>
		public static int RainTicksPerNotch(int pulseTicks, float rainRate, float fillPerPulse)
		{
			const int Never = int.MaxValue / 4;
			double perPulse = (double)rainRate * fillPerPulse;
			if (!(perPulse > 0) || pulseTicks <= 0)
			{
				return Never;
			}
			double t = pulseTicks / System.Math.Min(1.0, perPulse);
			return t >= Never ? Never : (int)System.Math.Round(t);   // 0.01f is 0.0099999998: round, not ceil
		}

		/// <summary>Capture down is a short act, not a fight: the pit already did the work.
		/// PROVISIONAL (no owner number): 3 seconds.</summary>
		public const int CaptureDownTicks = 180;

		/// <summary>What the capture-down warden does on reaching a lip cell.</summary>
		public enum CaptureStep
		{
			/// <summary>Touching the held pawn from open ground: pin it and take the moment.</summary>
			Hold,
			/// <summary>The held pawn moved out of reach (it wanders in the pit), or the warden is on a pit cell: find a new lip.</summary>
			Repath,
			/// <summary>It kept moving: end the job rather than chase forever.</summary>
			GiveUp,
		}

		/// <summary>How many times the warden walks to a fresh lip before giving up.</summary>
		public const int CaptureRepathLimit = 6;

		/// <summary>PIT_CAPTURE_FIX_HOSTILE_NOT_PRISONER: a held pawn is not frozen, so the lip the job was given can stop
		/// touching it before the warden arrives. Repath (bounded) instead of failing the hold.</summary>
		public static CaptureStep CaptureDownNext(bool wardenTouchesVictim, bool wardenOnPitFloor, int repaths)
		{
			if (wardenTouchesVictim && !wardenOnPitFloor)
			{
				return CaptureStep.Hold;
			}
			return repaths < CaptureRepathLimit ? CaptureStep.Repath : CaptureStep.GiveUp;
		}

		/// <summary>RIMMANDRAKE_HOLD_FLOWWORKS_PIT_PRISONERS_THREE_CAPTURE_FAULTS: can the warden take the held pawn from where it
		/// stands? Touching it, or from the rim (a ground square beside the pit) within talking range and in sight. The owner
		/// ruled the warden ADJACENT TO THE LIP ([B-item], 2026-09-17), never adjacent to the pawn: a raider on a pit square that
		/// no rim square the warden can walk to touches (the far column of a 2-wide moat, the centre of a 3x3 pit) was waited for
		/// until the repath budget ran out, and the capture ended with no prisoner and no message (live 2026-11-23).</summary>
		public static bool CaptureReach(bool touching, bool wardenAtRim, bool lineOfSight, float distToVictim)
		{
			return touching || (wardenAtRim && lineOfSight && distToVictim <= RadiusFor(LipKind.Interact));
		}

		/// <summary>RIMMANDRAKE_ENACT_PIT_MELEE_REACH_EQUALS_CLIMB_SIZE_DECIDES (owner 2026-11-23: <i>"anything that can't climb out
		/// also cannot melee attack out. Same for melee attacking 'down' into the pit. If you couldn't climb in you can't melee
		/// attack in."</i>): a hand weapon reaches across a depth step exactly when the attacker's own body takes that step,
		/// by the climb criterion (RM_PitTrapMath.BodyTakesStep), up and down alike. Equal depths are no step. A ramp is sloping
		/// ground and joins; a ladder and climbing gear move a body and lengthen no arm, so neither is asked.</summary>
		public static bool MeleeReaches(bool settingOn, int attackerD, int targetD, int bodyClimbLimit, bool diagonal, int cornerAD,
			int cornerBD, bool rampJoins, bool bodyFree)
		{
			return !settingOn || attackerD == targetD
				|| RM_PitTrapMath.BodyTakesStep(attackerD, targetD, bodyClimbLimit, diagonal, cornerAD, cornerBD, rampJoins, bodyFree);
		}

		/// <summary>May a melee searcher pick this target? It strikes it from where it stands, or the climb rule lets it walk onto the
		/// target's own square (then it walks in and fights there).</summary>
		public static bool MeleeTargetWorth(bool adjacent, bool strikes, bool walksOntoItsFloor)
		{
			return (adjacent && strikes) || walksOntoItsFloor;
		}

		/// <summary>Where the capture-down warden walks.</summary>
		public enum CaptureLip
		{
			/// <summary>A lip cell 8-adjacent to the held pawn: walk there and hold.</summary>
			Touch,
			/// <summary>No lip touches it (the centre of a 3x3 pit): wait at the nearest lip in talking range for it to come close.</summary>
			Wait,
			/// <summary>No lip at all within reach: the job cannot be done.</summary>
			None,
		}

		/// <summary>PITCAPTURE_DIAGNOSE_PRISONER_FLAG_BACKSLIDES: a held pawn on a cell no lip touches (the 3x3 pit's centre;
		/// testq J20261026T004751Z ended at 96,167) used to end the job at once with the repath budget unspent.</summary>
		public static CaptureLip CaptureLipPick(bool touchLipFound, bool nearLipFound)
		{
			return touchLipFound ? CaptureLip.Touch : nearLipFound ? CaptureLip.Wait : CaptureLip.None;
		}

		/// <summary>PROVISIONAL (no owner number): one second at the lip before looking again, so a repath gives the held
		/// pawn time to move instead of spending the whole budget in a few ticks.</summary>
		public const int CaptureRepathPauseTicks = 60;

		/// <summary>The pause before a walk: none on the first approach, CaptureRepathPauseTicks after a repath.</summary>
		public static int CapturePauseTicks(int repaths)
		{
			return repaths <= 0 ? 0 : CaptureRepathPauseTicks;
		}

		/// <summary>RIMMANDRAKE_TRACE_FLOWWORKS_AWAKE_PRISONER_MEAL_SKIPPED_ONE_RUN_IN_TWO: is a bedless pit prisoner hand-fed (a
		/// warden's FeedPatient from the lip) rather than brought food? Downed, or lying in medical rest, as vanilla feeds a
		/// patient in bed; never a prisoner standing, who gets food brought (vanilla's DeliverFood refuses anyone fed by hand).</summary>
		public static bool HandFedInPit(bool lipCare, bool canBeBroughtFood, bool downed, bool standing, bool seeksMedicalRest)
		{
			return lipCare && canBeBroughtFood && (downed || (!standing && seeksMedicalRest));
		}
	}
}
