// RIMMANDRAKE_FLOWWORKS_WALK_STATION_1_SOLVE_EVERY_PIT_EDGE: the pit's joins (the face sizes, the black outline, the pale lip band)
// in RM_PitReliefMath (PlanStep, JoinLines, JoinLips) against their offline model, src/RimMandrake/FlowWorks/model/pitedges.py,
// whose sweep reads every corner and join kind on all four sides (lines meet with no gap or spur and one width; lip bands meet
// with no overlap or notch; every face's foot meets its neighbour's). The golden is WRITTEN by `pitedges.py --golden write` (and
// `--golden check` fails when it drifts from the model); these checks fail when the C# drifts.
// His walk of FlowWorks 0.2.0, station 1, about 12:30 AM PST 2026-12-12: "Many, many strange corners, black outlines sometimes come
// together and sometimes overextend. Even the white highlights ... are sometimes overlapping each other and add whiteness.
// Sometimes they don't come together all the way leaving an empty notch."
// NOT proven here: the picture on screen (his walk), the shade tones.
using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks;

namespace RimMandrake.FlowWorks.SelfTest
{
	internal static class PitEdgeJoinChecks
	{
		// BEGIN JOIN GOLDEN (src/RimMandrake/FlowWorks/model/pitedges.py --golden write)
		internal static readonly float[][] JoinGolden =
		{
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 12f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 2f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 2f, 12f, 12f, 2f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 2f, 2f, 12f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f },
			new[] { 12f, 12f, 12f, 2f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 12f, 12f, 12f, 2f, 2f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 12f, 12f, 12f, 2f, 12f, 12f, 2f, 12f, 12f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 2f, 12f, 12f, 2f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 2f, 2f, 12f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 2f, 2f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f },
			new[] { 2f, 2f, 12f, 2f, 2f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 12f, 12f, 2f, 12f, 12f, 2f, 12f, 12f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 2f, 12f, 12f, 12f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 2f, 2f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 2f, 2f, 2f, 2f, 2f, 2f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 2f, 2f, 12f, 2f, 2f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 12f, 12f, 2f, 12f, 12f, 12f, 12f, 12f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 12f, 12f, 12f, 12f, 12f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 2f, 2f, 2f, 12f, 12f, 12f, 12f, 12f, 12f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 2f, 2f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 2f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 12f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 2f, 12f, 12f, 12f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 2f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 4f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0.07f, 0f, 0.07f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 12f, 12f, 12f, 2f, 12f, 12f, 12f, 12f, 12f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 2f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 8f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 12f, 12f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 0.035f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 12f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 2f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 0.035f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 12f, 12f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 12f, 8f, 8f, 12f, 12f, 12f, 12f, 12f, 12f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 12f, 12f, 2f, 12f, 12f, 2f, 0.40917f, 0f, 0.29836f, 0f, 0.24356f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 12f, 2f, 12f, 12f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 8f, 8f, 8f, 2f, 12f, 12f, 2f, 12f, 12f, 0.40917f, 0.29836f, 0f, 0.24356f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 2f, 12f, 12f, 2f, 12f, 12f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 12f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 2f, 8f, 8f, 8f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.75644f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 2f, 12f, 12f, 2f, 12f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 12f, 12f, 2f, 12f, 12f, 8f, 8f, 8f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.24356f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 8f, 8f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 12f, 12f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 12f, 12f, 2f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.24356f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0.965f, 1f, 1f, 1f, 4f, 0f, 1f, 0.75644f, 1f, 0.75644f, 0.93f, 0f, 0.93f },
			new[] { 12f, 2f, 12f, 8f, 8f, 8f, 8f, 8f, 8f, 0.51577f, 0f, 0f, 0f, 0f, 0.51577f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 2f, 12f, 12f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.24356f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 0.035f, 1f, 1f, 4f, 0.24356f, 1f, 1f, 1f, 1f, 0.93f, 0.24356f, 0.93f },
			new[] { 12f, 12f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 8f, 8f, 8f, 8f, 8f, 12f, 8f, 8f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 12f, 12f, 12f, 8f, 12f, 12f, 8f, 12f, 12f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 8f, 12f, 12f, 8f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 12f, 8f, 8f, 12f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 8f, 12f, 8f, 8f, 12f, 8f, 8f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 0.035f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 12f, 12f, 8f, 12f, 12f, 8f, 2f, 2f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 8f, 12f, 12f, 8f, 2f, 2f, 8f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 12f, 8f, 8f, 2f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 8f, 12f, 8f, 8f, 2f, 8f, 8f, 12f, 0f, 0f, 0.24356f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 12f, 12f, 8f, 2f, 2f, 8f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 12f, 12f, 12f, 2f, 2f, 2f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 12f, 12f, 8f, 2f, 2f, 8f, 12f, 12f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 12f, 8f, 8f, 2f, 8f, 8f, 12f, 8f, 8f, 0f, 0.24356f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 2f, 8f, 8f, 12f, 8f, 8f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.24356f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0.965f, 1f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.55423f, 1f, 0.48423f },
			new[] { 8f, 2f, 2f, 8f, 12f, 12f, 8f, 12f, 12f, 0.63183f, 0.19322f, 0f, 0f, 0f, 0.51577f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.48423f, 0f },
			new[] { 2f, 2f, 8f, 12f, 12f, 8f, 12f, 12f, 8f, 0.63183f, 0f, 0.19322f, 0f, 0f, 0.63183f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.48423f, 0f },
			new[] { 2f, 8f, 8f, 12f, 8f, 8f, 12f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.24356f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 0.035f, 1f, 1f, 4f, 0f, 0.48423f, 0.07f, 0.55423f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 8f, 12f, 8f, 8f, 12f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 12f, 12f, 8f, 12f, 12f, 12f, 12f, 12f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 8f, 12f, 12f, 8f, 12f, 12f, 12f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 12f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 2f, 2f, 2f, 2f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0.93f, 0.07f, 1f, 0.07f, 1f, 0f, 0.93f, 0f },
			new[] { 2f, 2f, 2f, 2f, 2f, 2f, 2f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 2f, 2f, 2f, 2f, 2f, 2f, 12f, 12f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 2f, 2f, 2f, 2f, 2f, 2f, 12f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 0.07f, 0.07f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 2f, 2f, 2f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 2f, 2f, 2f, 12f, 12f, 2f, 12f, 12f, 0.63183f, 0.29836f, 0f, 0f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 2f, 2f, 2f, 12f, 12f, 2f, 12f, 12f, 2f, 0.63183f, 0f, 0.29836f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 2f, 2f, 2f, 12f, 2f, 2f, 12f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 12f, 2f, 2f, 12f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 12f, 12f, 2f, 12f, 12f, 2f, 2f, 2f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 2f, 2f, 2f, 2f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 12f, 2f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0.93f, 1f, 1f, 1f, 1f, 0.93f, 0.93f, 0.93f },
			new[] { 2f, 12f, 12f, 2f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 12f, 12f, 2f, 2f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 12f, 2f, 2f, 2f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.93f, 0f, 0.93f },
			new[] { 0f, 0f, 0f, 0f, 12f, 12f, 0f, 2f, 2f, 0.66207f, 0.31264f, 0f, 0f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0.1166f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 2f, 2f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 2f, 12f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 12f, 12f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0.66207f, 0f, 0.31264f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 2f, 2f, 0f, 2f, 2f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.1166f, 1f, 1f, 1f, 1f, 0.93f, 0.1166f, 0.93f },
			new[] { 12f, 12f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 2f, 2f, 0f, 2f, 2f, 0f, 2f, 2f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 2f, 2f, 0f, 2f, 2f, 0f, 12f, 12f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.1166f, 0.07f, 1f, 0.07f, 1f, 0f, 0.1166f, 0f },
			new[] { 0f, 2f, 2f, 0f, 12f, 12f, 0f, 0f, 0f, 0.63183f, 0.31264f, 0f, 0.1166f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.1166f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 2f, 2f, 2f, 12f, 12f, 12f, 0f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 2f, 2f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 2f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 2f, 0f, 12f, 2f, 0.66207f, 0.31264f, 0.29836f, 0f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.75307f, 0f },
			new[] { 0f, 0f, 0f, 12f, 2f, 2f, 12f, 2f, 2f, 0.24693f, 0f, 0f, 0f, 0f, 0.24693f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0f, 0.75307f, 0.07f, 0.75307f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 0f, 0f, 2f, 2f, 2f, 2f, 2f, 2f, 0.24693f, 0f, 0f, 0f, 0f, 0.24693f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 2f, 2f, 12f, 2f, 2f, 12f, 0.24693f, 0f, 0f, 0f, 0f, 0.24693f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.75307f, 1f, 0.75307f },
			new[] { 0f, 0f, 0f, 2f, 12f, 0f, 2f, 12f, 0f, 0.66207f, 0.29836f, 0.31264f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.75307f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 2f, 0f, 12f, 2f, 0f, 12f, 2f, 0f, 0.31264f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 2f, 12f, 0f, 2f, 12f, 0f, 12f, 12f, 0f, 0f, 0.29836f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 2f, 12f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 12f, 2f, 0f, 12f, 2f, 0f, 12f, 12f, 0f, 0.31264f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 2f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 12f, 0f, 12f, 12f, 0.66207f, 0.31264f, 0f, 0f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 12f, 12f, 2f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 12f, 2f, 2f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 2f, 2f, 2f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 0f, 2f, 2f, 0f, 0.66207f, 0f, 0.31264f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.8834f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 0f, 2f, 2f, 0f, 2f, 2f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.8834f, 1f, 0.8834f, 0.93f, 0f, 0.93f },
			new[] { 2f, 2f, 0f, 2f, 2f, 0f, 2f, 2f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 2f, 2f, 0f, 2f, 2f, 0f, 12f, 12f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.8834f, 0.07f, 0.8834f, 0f, 0f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 12f, 12f, 0f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 2f, 2f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0.63183f, 0f, 0.31264f, 0f, 0.1166f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 0.8834f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 0f, 12f, 12f, 0f, 2f, 12f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 12f, 12f, 0f, 2f, 12f, 0f, 2f, 12f, 0f, 0f, 0.29836f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 12f, 0f, 12f, 2f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 2f, 12f, 0f, 2f, 12f, 0f, 2f, 12f, 0f, 0f, 0.29836f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 2f, 0f, 12f, 2f, 0f, 0.31264f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 2f, 0f, 12f, 2f, 0f, 0f, 0f, 0f, 0.31264f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 2f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 2f, 2f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 12f, 0f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 2f, 2f, 0f, 12f, 12f, 0.24693f, 0.1166f, 0f, 0f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.1166f, 0.07f, 1f, 0.07f, 1f, 0f, 0.1166f, 0f },
			new[] { 0f, 0f, 0f, 2f, 2f, 2f, 12f, 12f, 12f, 0.24693f, 0f, 0f, 0f, 0f, 0.24693f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 0f, 0f, 0f, 2f, 2f, 0f, 12f, 12f, 0f, 0.24693f, 0f, 0.1166f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.8834f, 0.07f, 0.8834f, 0f, 0f, 0f },
			new[] { 0f, 2f, 2f, 0f, 12f, 12f, 0f, 12f, 12f, 0.63183f, 0.31264f, 0f, 0.1166f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.1166f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 2f, 2f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0.63183f, 0f, 0.31264f, 0f, 0.1166f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.8834f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 2f, 12f, 12f, 2f, 0.66207f, 0f, 0.29836f, 0f, 0f, 0.66207f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.75307f, 0f },
			new[] { 0f, 0f, 0f, 12f, 2f, 0f, 12f, 2f, 0f, 0.24693f, 0f, 0.1166f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.75307f, 0.07f, 0.75307f, 0.07f, 0f, 0f, 0f },
			new[] { 12f, 2f, 0f, 12f, 2f, 0f, 12f, 2f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 2f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 2f, 0f, 12f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 12f, 0f, 2f, 2f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.1166f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 0f, 12f, 12f, 0f, 2f, 2f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.8834f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 2f, 2f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.1166f, 1f, 1f, 1f, 1f, 0.93f, 0.1166f, 0.93f },
			new[] { 12f, 12f, 12f, 2f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 12f, 12f, 0f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.8834f, 1f, 0.8834f, 0.93f, 0f, 0.93f },
			new[] { 0f, 0f, 0f, 0f, 2f, 12f, 0f, 2f, 12f, 0.24693f, 0.1166f, 0f, 0f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.75307f, 1f, 0.75307f },
			new[] { 0f, 0f, 0f, 2f, 12f, 12f, 2f, 12f, 12f, 0.66207f, 0.29836f, 0f, 0f, 0f, 0.24693f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.75307f, 0f },
			new[] { 0f, 2f, 12f, 0f, 2f, 12f, 0f, 2f, 12f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 0f, 2f, 12f, 0f, 2f, 12f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 12f, 12f, 2f, 12f, 12f, 0f, 0f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 2f, 2f, 0f, 2f, 2f, 0.24693f, 0.1166f, 0f, 0f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 2f, 2f, 8f, 2f, 2f, 8f, 0.24693f, 0f, 0f, 0f, 0f, 0.24693f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.75307f, 1f, 0.75307f },
			new[] { 0f, 0f, 0f, 2f, 8f, 8f, 2f, 8f, 8f, 0.58581f, 0.24356f, 0f, 0f, 0f, 0.24693f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.75307f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.58581f, 0f, 0.27663f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 2f, 2f, 8f, 2f, 2f, 8f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 2f, 8f, 8f, 2f, 8f, 8f, 12f, 12f, 12f, 0f, 0.24356f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.24356f, 0.07f, 1f, 0.07f, 1f, 0f, 0.24356f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 12f, 12f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.72337f, 0.07f, 0.72337f, 0f, 0f, 0f },
			new[] { 2f, 2f, 8f, 12f, 12f, 12f, 12f, 12f, 12f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 2f, 8f, 8f, 12f, 12f, 12f, 12f, 12f, 12f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0.22266f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.24356f, 0.965f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0.40917f, 0f, 0.31264f, 0f, 0.27663f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.72337f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 2f, 2f, 0f, 2f, 2f, 0f, 0.24693f, 0f, 0.1166f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 2f, 12f, 12f, 8f, 0f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 2f, 2f, 12f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 2f, 2f, 0f, 2f, 2f, 0f, 8f, 8f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.8834f, 0.07f, 0.8834f, 0f, 0f, 0f },
			new[] { 12f, 12f, 2f, 12f, 12f, 8f, 12f, 12f, 8f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.10515f, 0.29836f, 2f, 0.965f, 0f, 1f, 0.48423f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 2f, 2f, 12f, 8f, 8f, 12f, 8f, 8f, 0.51577f, 0f, 0f, 0f, 0f, 0.51577f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0f, 0.48423f, 0.07f, 0.48423f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.51577f, 0f, 0.27663f, 0f, 0.1166f, 0.51577f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.8834f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 8f, 12f, 12f, 8f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 12f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 12f, 0f, 8f, 8f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.27663f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 8f, 8f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.75644f, 0.035f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 8f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 12f, 12f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.27663f, 1f, 1f, 1f, 1f, 0.93f, 0.27663f, 0.93f },
			new[] { 12f, 12f, 12f, 8f, 8f, 2f, 8f, 8f, 2f, 0f, 0f, 0.24356f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.75644f, 1f, 0.75644f, 0.93f, 0f, 0.93f },
			new[] { 12f, 12f, 12f, 8f, 2f, 2f, 8f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 2f, 8f, 8f, 2f, 0f, 0f, 0f, 0f, 0f, 0.24356f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 2f, 2f, 8f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 2f, 2f, 0f, 2f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 8f, 0f, 8f, 8f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 12f, 8f, 8f, 12f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.41419f, 1f, 0.41419f },
			new[] { 0f, 0f, 0f, 8f, 12f, 12f, 8f, 12f, 12f, 0.66207f, 0.19322f, 0f, 0f, 0f, 0.58581f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.41419f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 0f, 2f, 2f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.1166f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 12f, 8f, 8f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 12f, 12f, 8f, 12f, 12f, 2f, 12f, 12f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 0f, 2f, 2f, 0f, 2f, 2f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.1166f, 1f, 1f, 1f, 1f, 0.93f, 0.1166f, 0.93f },
			new[] { 8f, 8f, 12f, 2f, 2f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 8f, 12f, 12f, 2f, 12f, 12f, 2f, 12f, 12f, 0f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 2f, 2f, 0f, 2f, 2f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 2f, 8f, 0f, 2f, 8f, 0.24693f, 0.1166f, 0f, 0f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.75307f, 1f, 0.75307f },
			new[] { 0f, 0f, 0f, 8f, 12f, 0f, 8f, 12f, 0f, 0.66207f, 0.19322f, 0.31264f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.41419f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 2f, 8f, 0f, 2f, 8f, 0f, 12f, 12f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 2f, 4f, 0.1166f, 0.07f, 1f, 0.07f, 1f, 0f, 0.1166f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 8f, 12f, 8f, 8f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 12f, 0f, 8f, 12f, 0f, 12f, 12f, 0f, 0f, 0.19322f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 2f, 8f, 0f, 12f, 12f, 0f, 0f, 0f, 0.63183f, 0.31264f, 0f, 0.1166f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.1166f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 2f, 8f, 8f, 12f, 12f, 12f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0.22266f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.24356f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 2f, 0f, 12f, 8f, 0.66207f, 0.31264f, 0.29836f, 0f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.75307f, 0f },
			new[] { 0f, 0f, 0f, 12f, 2f, 2f, 12f, 8f, 8f, 0.24693f, 0f, 0f, 0f, 0f, 0.24693f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 0.75307f, 0.07f, 0.75307f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 0f, 0f, 0f, 2f, 2f, 0f, 8f, 8f, 0f, 0.24693f, 0f, 0.1166f, 0f, 0f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.8834f, 0.07f, 0.8834f, 0f, 0f, 0f },
			new[] { 0f, 12f, 2f, 0f, 12f, 8f, 0f, 12f, 8f, 0f, 0.31264f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.10515f, 0.29836f, 3f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.48423f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 12f, 8f, 0f, 12f, 8f, 0f, 12f, 12f, 0f, 0.31264f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 12f, 8f, 8f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 0f, 12f, 8f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 12f, 12f, 12f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0.31264f, 0f, 0.27663f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 0.72337f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 12f, 0f, 12f, 8f, 0.66207f, 0.31264f, 0f, 0f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 12f, 8f, 8f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 8f, 8f, 2f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.75644f, 0.035f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 0f, 8f, 2f, 0f, 0.66207f, 0f, 0.31264f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.8834f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 8f, 0f, 12f, 8f, 0f, 0.31264f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 8f, 8f, 12f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f },
			new[] { 12f, 12f, 0f, 8f, 2f, 0f, 8f, 2f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 2f, 4f, 0f, 1f, 0.8834f, 1f, 0.8834f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 12f, 8f, 0f, 12f, 8f, 0f, 0f, 0f, 0f, 0.31264f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 2f, 0f, 8f, 2f, 0f, 0f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 12f, 0f, 8f, 8f, 0.66207f, 0.31264f, 0f, 0f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0.27663f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 8f, 8f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 0f, 8f, 12f, 0f, 0.66207f, 0f, 0.31264f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 8f, 8f, 12f, 8f, 8f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 12f, 12f, 0f, 8f, 12f, 0f, 8f, 12f, 0f, 0f, 0.19322f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 12f, 0f, 8f, 12f, 0f, 2f, 12f, 0f, 0f, 0.19322f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 0f, 2f, 2f, 0f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.1166f, 1f, 1f, 1f, 1f, 0.93f, 0.1166f, 0.93f },
			new[] { 8f, 8f, 12f, 2f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 8f, 12f, 0f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 0f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 0.035f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 0f, 12f, 0f, 0f, 12f, 0f, 0f, 0.31264f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 0f, 0f, 12f, 0f, 0f, 0f, 0f, 0f, 0.31264f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 12f, 12f, 12f, 12f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 12f, 0f, 0f, 0f, 0.66207f, 0.31264f, 0f, 0f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 12f, 12f, 12f, 12f, 0f, 0f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 12f, 12f, 12f, 12f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.31264f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.035f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 0f, 0f, 12f, 0f, 0.66207f, 0.31264f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 0f, 0f, 12f, 0f, 12f, 12f, 12f, 0f, 0.31264f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 12f, 12f, 12f, 12f, 12f, 12f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 12f, 0f, 12f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.31264f, 0.66207f, 0.31264f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 0f, 0f, 12f, 12f, 12f, 12f, 12f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 12f, 0f, 12f, 12f, 0f, 12f, 12f, 12f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 0f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.31264f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 0f, 0f, 12f, 12f, 12f, 12f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0.66207f, 0f, 0.31264f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 0f, 2f, 12f, 0f, 0.66207f, 0f, 0.31264f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 12f, 12f, 0f, 2f, 2f, 0f, 12f, 12f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 2f, 4f, 0.1166f, 1f, 1f, 1f, 1f, 0.93f, 0.1166f, 0.93f, 4f, 0.1166f, 0.07f, 1f, 0.07f, 1f, 0f, 0.1166f, 0f },
			new[] { 12f, 12f, 12f, 2f, 2f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 12f, 12f, 0f, 2f, 12f, 0f, 12f, 12f, 0f, 0f, 0.29836f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 2f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 12f, 2f, 12f, 12f, 2f, 12f, 0.24693f, 0f, 0f, 0f, 0f, 0.24693f, 0.24693f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 2f, 4f, 0f, 0.75307f, 0.07f, 0.75307f, 0.07f, 0f, 0f, 0f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.75307f, 1f, 0.75307f },
			new[] { 12f, 2f, 12f, 12f, 2f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 0f, 12f, 2f, 0f, 12f, 12f, 0f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.29836f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 2f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0.63183f, 0f, 0f, 0f, 0f, 0.63183f, 0.63183f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 0f, 12f, 12f, 0f, 12f, 2f, 0.66207f, 0.31264f, 0f, 0f, 0f, 0f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 2f, 0f, 12f, 12f, 0f, 0.31264f, 0.29836f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 12f, 12f, 2f, 2f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 12f, 12f, 0f, 2f, 2f, 0f, 12f, 12f, 0f, 0f, 0f, 0.1166f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 2f, 4f, 0f, 1f, 0.8834f, 1f, 0.8834f, 0.93f, 0f, 0.93f, 4f, 0f, 0.07f, 0.8834f, 0.07f, 0.8834f, 0f, 0f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 12f, 2f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 2f, 12f, 12f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 12f, 2f, 12f, 12f, 2f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 2f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 0f, 0f, 0f, 0f, 8f, 12f, 0f, 8f, 8f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.41419f, 1f, 0.41419f },
			new[] { 0f, 0f, 0f, 8f, 12f, 12f, 8f, 8f, 12f, 0.66207f, 0.19322f, 0f, 0f, 0f, 0.58581f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 0.41419f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 8f, 12f, 12f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 8f, 12f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.93f, 1f, 1f, 1f, 1f, 0.93f, 0.93f, 0.93f },
			new[] { 8f, 12f, 12f, 8f, 8f, 12f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 12f, 12f, 12f, 8f, 12f, 12f, 8f, 8f, 12f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 12f, 12f, 0f, 12f, 12f, 0f, 8f, 12f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 12f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0.93f, 1f, 1f, 1f, 1f, 0.93f, 0.93f, 0.93f },
			new[] { 12f, 12f, 0f, 8f, 12f, 0f, 8f, 8f, 0f, 0f, 0.19322f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 0.72337f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 12f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0.93f, 1f, 1f, 1f, 1f, 0.93f, 0.93f, 0.93f },
			new[] { 8f, 12f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.72337f, 1f, 0.72337f, 0.93f, 0f, 0.93f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 8f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 8f, 8f, 12f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0.93f, 0.07f, 1f, 0.07f, 1f, 0f, 0.93f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 0f, 8f, 12f, 0f, 0.58581f, 0f, 0.27663f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.72337f, 0.07f, 0.72337f, 0f, 0f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0.93f, 0.07f, 1f, 0.07f, 1f, 0f, 0.93f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 12f, 8f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 8f, 0f, 8f, 12f, 0f, 12f, 12f, 0f, 0.40917f, 0.19322f, 0.31264f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 0.72337f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 0f, 8f, 12f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.93f, 0.07f, 1f, 0.07f, 1f, 0f, 0.93f, 0f },
			new[] { 8f, 8f, 12f, 8f, 12f, 12f, 12f, 12f, 12f, 0.40917f, 0.19322f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 12f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 12f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 8f, 12f, 8f, 12f, 12f, 0f, 0f, 0f, 0.40917f, 0.19322f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 12f, 12f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 8f, 0f, 12f, 8f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.27663f, 0.07f, 1f, 0.07f, 1f, 0f, 0.27663f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 12f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.07f, 0.07f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 8f, 8f, 0f, 12f, 8f, 0f, 12f, 12f, 0.40917f, 0.31264f, 0.19322f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.27663f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 12f, 8f, 8f, 12f, 12f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 12f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 0.07f, 0.07f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 12f, 8f, 0f, 12f, 12f, 0f, 12f, 12f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 12f, 12f, 8f, 12f, 12f, 12f, 0.40917f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 12f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.07f, 0.07f, 0.07f, 0f, 0f, 0f },
			new[] { 12f, 12f, 8f, 12f, 12f, 12f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 12f, 12f, 8f, 0f, 0f, 0f, 0.40917f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 0f, 12f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 12f, 12f, 12f, 8f, 0.66207f, 0f, 0f, 0f, 0f, 0.66207f, 0.66207f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 12f, 12f, 8f, 12f, 8f, 8f, 0.66207f, 0f, 0.19322f, 0f, 0f, 0.66207f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 0.41419f, 0f },
			new[] { 0f, 0f, 0f, 12f, 8f, 0f, 8f, 8f, 0f, 0.58581f, 0f, 0.27663f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.41419f, 0.07f, 0.41419f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 12f, 12f, 0f, 12f, 12f, 0f, 12f, 8f, 0f, 0.31264f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 12f, 12f, 12f, 12f, 12f, 8f, 12f, 8f, 8f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 12f, 8f, 12f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f },
			new[] { 12f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.93f, 0f, 0.93f },
			new[] { 0f, 12f, 12f, 0f, 12f, 8f, 0f, 8f, 8f, 0f, 0.31264f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.27663f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 12f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.93f, 0f, 0.93f },
			new[] { 0f, 12f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.27663f, 1f, 1f, 1f, 1f, 0.93f, 0.27663f, 0.93f },
			new[] { 12f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.93f, 0f, 0.93f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 8f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 8f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 0f, 0f, 8f, 8f, 8f, 8f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 0f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 0f, 8f, 8f, 8f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 0f, 8f, 8f, 8f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 0f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 4f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 0.035f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 8f, 0f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 0.035f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 8f, 8f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f },
			new[] { 8f, 4f, 4f, 8f, 8f, 8f, 8f, 8f, 8f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 4f, 4f, 4f, 8f, 8f, 0f, 8f, 8f, 0f, 0.40917f, 0f, 0.27663f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 4f, 4f, 0f, 8f, 8f, 0f, 8f, 8f, 0.40917f, 0.27663f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 4f, 4f, 8f, 8f, 8f, 8f, 8f, 8f, 8f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 4f, 4f, 4f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.80678f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 4f, 4f, 4f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.19322f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 4f, 4f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 4f, 8f, 8f, 4f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 8f, 8f, 0f, 4f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0.965f, 1f, 1f, 1f, 4f, 0f, 1f, 0.80678f, 1f, 0.80678f, 0.93f, 0f, 0.93f },
			new[] { 8f, 0f, 8f, 4f, 4f, 4f, 4f, 4f, 4f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 4f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 0.035f, 1f, 1f, 4f, 0.19322f, 1f, 1f, 1f, 1f, 0.93f, 0.19322f, 0.93f },
			new[] { 8f, 8f, 4f, 4f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f },
			new[] { 4f, 4f, 4f, 4f, 4f, 8f, 4f, 4f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 8f, 8f, 8f, 4f, 8f, 8f, 4f, 8f, 8f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 4f, 8f, 8f, 4f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 4f, 4f, 8f, 4f, 4f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 4f, 4f, 8f, 4f, 4f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 0.035f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 4f, 8f, 8f, 4f, 8f, 8f, 4f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 4f, 8f, 8f, 4f, 0f, 0f, 4f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 8f, 4f, 4f, 0f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 4f, 4f, 8f, 4f, 4f, 0f, 4f, 4f, 8f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 0f, 4f, 4f, 8f, 4f, 4f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 4f, 4f, 0f, 4f, 4f, 8f, 4f, 4f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0.965f, 1f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.66083f, 1f, 0.59083f },
			new[] { 4f, 0f, 0f, 4f, 8f, 8f, 4f, 8f, 8f, 0.58581f, 0.19322f, 0f, 0f, 0f, 0.40917f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.59083f, 0f },
			new[] { 0f, 0f, 4f, 8f, 8f, 4f, 8f, 8f, 4f, 0.58581f, 0f, 0.19322f, 0f, 0f, 0.58581f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.59083f, 0f },
			new[] { 0f, 4f, 4f, 8f, 4f, 4f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 0.035f, 1f, 1f, 4f, 0f, 0.59083f, 0.07f, 0.66083f, 0.07f, 0f, 0f, 0f },
			new[] { 4f, 4f, 8f, 4f, 4f, 8f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 4f, 8f, 8f, 4f, 8f, 8f, 8f, 8f, 8f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 4f, 8f, 8f, 4f, 8f, 8f, 8f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 8f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 8f, 0f, 0f, 0f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 0f, 0f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 0f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 0f, 0f, 8f, 0f, 0.58581f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 0f, 0f, 8f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 0f, 8f, 8f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 0f, 0f, 8f, 8f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 8f, 8f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 8f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0.27663f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 0f, 0f, 8f, 8f, 8f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 0f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 8f, 8f, 0f, 0f, 8f, 0f, 0f, 8f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 0f, 8f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 0f, 0f, 8f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 4f, 4f, 0f, 4f, 4f, 0.40917f, 0.19322f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 4f, 4f, 0f, 4f, 4f, 0f, 0.40917f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 4f, 4f, 0f, 4f, 4f, 8f, 8f, 8f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.19322f, 0.07f, 1f, 0.07f, 1f, 0f, 0.19322f, 0f },
			new[] { 4f, 4f, 0f, 4f, 4f, 0f, 8f, 8f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.80678f, 0.07f, 0.80678f, 0f, 0f, 0f },
			new[] { 0f, 0f, 4f, 8f, 8f, 8f, 8f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 4f, 4f, 8f, 8f, 8f, 8f, 8f, 8f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0.17664f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.19322f, 0.965f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 4f, 4f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.40917f, 0f, 0.27663f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.80678f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 4f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 4f, 8f, 8f, 4f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.08341f, 0.27663f, 2f, 0.965f, 0f, 1f, 0.59083f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 0f, 0f, 8f, 4f, 4f, 8f, 4f, 4f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0f, 0.59083f, 0.07f, 0.59083f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 8f, 4f, 8f, 8f, 4f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 4f, 4f, 0f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 0f, 4f, 4f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.19322f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.80678f, 0.035f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 0f, 4f, 4f, 0f, 4f, 4f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.19322f, 1f, 1f, 1f, 1f, 0.93f, 0.19322f, 0.93f },
			new[] { 8f, 8f, 8f, 4f, 4f, 0f, 4f, 4f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.80678f, 1f, 0.80678f, 0.93f, 0f, 0.93f },
			new[] { 0f, 4f, 4f, 0f, 4f, 4f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 4f, 4f, 8f, 4f, 4f, 8f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.59083f, 1f, 0.59083f },
			new[] { 0f, 0f, 0f, 4f, 8f, 8f, 4f, 8f, 8f, 0.58581f, 0.19322f, 0f, 0f, 0f, 0.40917f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.59083f, 0f },
			new[] { 4f, 4f, 8f, 4f, 4f, 8f, 0f, 0f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 4f, 8f, 8f, 4f, 8f, 8f, 0f, 8f, 8f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 4f, 8f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 4f, 8f, 0f, 4f, 8f, 0f, 0.58581f, 0.19322f, 0.27663f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.59083f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 4f, 8f, 4f, 4f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 4f, 8f, 0f, 4f, 8f, 0f, 8f, 8f, 0f, 0f, 0.19322f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 4f, 0f, 8f, 8f, 0f, 0f, 0f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 4f, 4f, 8f, 8f, 8f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0.17664f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.19322f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 4f, 4f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 4f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 0f, 0f, 8f, 4f, 0.58581f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 4f, 0f, 8f, 4f, 0f, 0.27663f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.08341f, 0.27663f, 3f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.59083f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 8f, 4f, 0f, 8f, 4f, 0f, 8f, 8f, 0f, 0.27663f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 8f, 4f, 4f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 0f, 8f, 4f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 8f, 8f, 8f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 4f, 4f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0.27663f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 0.80678f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 8f, 0f, 8f, 4f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 8f, 4f, 4f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 4f, 4f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.80678f, 0.035f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 0f, 4f, 0f, 0f, 0.58581f, 0f, 0.27663f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 4f, 0f, 8f, 4f, 0f, 0.27663f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 4f, 4f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 8f, 4f, 0f, 8f, 4f, 0f, 0f, 0f, 0f, 0.27663f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 8f, 0f, 4f, 4f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0.19322f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 4f, 4f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 0f, 4f, 8f, 0f, 0.58581f, 0f, 0.27663f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 4f, 4f, 8f, 4f, 4f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 8f, 8f, 0f, 4f, 8f, 0f, 4f, 8f, 0f, 0f, 0.19322f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 8f, 0f, 4f, 8f, 0f, 0f, 8f, 0f, 0f, 0.19322f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 4f, 8f, 0f, 0f, 8f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 8f, 0f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 0.035f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 0f, 8f, 0f, 0f, 8f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 8f, 8f, 8f, 8f, 0f, 0f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 8f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.035f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 0f, 8f, 8f, 8f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 8f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 0f, 0f, 8f, 8f, 8f, 8f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 0f, 0f, 8f, 0f, 0.58581f, 0f, 0.27663f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 8f, 8f, 0f, 0f, 8f, 0f, 8f, 8f, 0f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 8f, 0f, 0f, 8f, 8f, 0f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.27663f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 0f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 0f, 8f, 8f, 0f, 8f, 0f, 0.58581f, 0.27663f, 0f, 0f, 0f, 0f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 0f, 0f, 8f, 8f, 0f, 0.27663f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 8f, 0f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 0f, 4f, 8f, 0f, 4f, 4f, 0.40917f, 0.19322f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.59083f, 1f, 0.59083f },
			new[] { 0f, 0f, 0f, 4f, 8f, 8f, 4f, 4f, 8f, 0.58581f, 0.19322f, 0f, 0f, 0f, 0.40917f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 0.59083f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 4f, 8f, 8f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 4f, 8f, 0f, 4f, 4f, 0f, 4f, 4f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.93f, 1f, 1f, 1f, 1f, 0.93f, 0.93f, 0.93f },
			new[] { 4f, 8f, 8f, 4f, 4f, 8f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 0.93f, 1f, 0.93f },
			new[] { 8f, 8f, 8f, 4f, 8f, 8f, 4f, 4f, 8f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 8f, 8f, 0f, 8f, 8f, 0f, 4f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0f, 0.035f, 0.035f, 0f },
			new[] { 0f, 4f, 4f, 0f, 4f, 4f, 0f, 4f, 4f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 4f, 4f, 8f, 4f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0.93f, 1f, 1f, 1f, 1f, 0.93f, 0.93f, 0.93f },
			new[] { 8f, 8f, 0f, 4f, 8f, 0f, 4f, 4f, 0f, 0f, 0.19322f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0f, 0.80678f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 0f },
			new[] { 4f, 4f, 8f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0.93f, 1f, 1f, 1f, 1f, 0.93f, 0.93f, 0.93f },
			new[] { 4f, 8f, 0f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.80678f, 1f, 0.80678f, 0.93f, 0f, 0.93f },
			new[] { 0f, 0f, 0f, 4f, 4f, 4f, 4f, 4f, 4f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 0f },
			new[] { 0f, 0f, 0f, 4f, 4f, 4f, 4f, 4f, 8f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0.93f, 0.07f, 1f, 0.07f, 1f, 0f, 0.93f, 0f },
			new[] { 0f, 0f, 0f, 4f, 4f, 0f, 4f, 8f, 0f, 0.40917f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.80678f, 0.07f, 0.80678f, 0f, 0f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 4f, 4f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0.93f, 0.07f, 1f, 0.07f, 1f, 0f, 0.93f, 0f },
			new[] { 4f, 4f, 4f, 4f, 4f, 8f, 4f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 1f, 0.07f, 0.93f, 0.07f, 0.93f, 1f, 1f, 1f },
			new[] { 4f, 4f, 0f, 4f, 8f, 0f, 8f, 8f, 0f, 0.40917f, 0.19322f, 0.27663f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 0.80678f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 4f, 4f, 0f, 4f, 4f, 0f, 4f, 8f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.93f, 0.07f, 1f, 0.07f, 1f, 0f, 0.93f, 0f },
			new[] { 4f, 4f, 8f, 4f, 8f, 8f, 8f, 8f, 8f, 0.40917f, 0.19322f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 4f, 8f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0.965f, 0f, 1f, 1f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 4f, 4f, 0f, 4f, 8f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 1f, 4f, 1f, 0f, 0.93f, 0f, 0.93f, 1f, 1f, 1f },
			new[] { 4f, 4f, 8f, 4f, 8f, 8f, 0f, 0f, 0f, 0.40917f, 0.19322f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0f },
			new[] { 4f, 8f, 8f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0.965f, 0.035f, 1f, 0f },
			new[] { 0f, 0f, 0f, 0f, 4f, 4f, 0f, 8f, 4f, 0.40917f, 0.19322f, 0f, 0f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.19322f, 0.07f, 1f, 0.07f, 1f, 0f, 0.19322f, 0f },
			new[] { 0f, 0f, 0f, 4f, 4f, 4f, 8f, 4f, 4f, 0.40917f, 0f, 0f, 0f, 0f, 0.40917f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0.965f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.07f, 0.07f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 4f, 4f, 0f, 8f, 4f, 0f, 8f, 8f, 0.40917f, 0.27663f, 0.19322f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.19322f, 0.965f, 1f, 1f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 4f, 4f, 8f, 4f, 4f, 8f, 8f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 0.07f, 1f, 0.07f, 1f, 0f, 0f, 0f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.07f, 0f, 0.07f },
			new[] { 4f, 4f, 4f, 4f, 4f, 4f, 8f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 0.07f, 0.07f, 0.07f, 0.07f, 0f, 0f, 0f },
			new[] { 4f, 4f, 0f, 4f, 4f, 0f, 4f, 4f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 0f, 8f, 4f, 0f, 8f, 8f, 0f, 8f, 8f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 8f, 8f, 4f, 8f, 8f, 8f, 0.40917f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 4f, 0f, 4f, 4f, 0f, 8f, 4f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.07f, 0.07f, 0.07f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 8f, 4f, 8f, 8f, 8f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0.965f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 8f, 8f, 4f, 0f, 0f, 0f, 0.40917f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 4f, 4f, 0f, 8f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 8f, 8f, 8f, 4f, 0.58581f, 0f, 0f, 0f, 0f, 0.58581f, 0.58581f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 0f, 0f, 0f, 8f, 8f, 4f, 8f, 4f, 4f, 0.58581f, 0f, 0.19322f, 0f, 0f, 0.58581f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0f, 0.965f, 1f, 1f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 0.59083f, 0f },
			new[] { 0f, 0f, 0f, 8f, 4f, 0f, 4f, 4f, 0f, 0.40917f, 0f, 0.19322f, 0f, 0f, 0.40917f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0.965f, 1f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 0.59083f, 0.07f, 0.59083f, 0.07f, 0f, 0f, 0f },
			new[] { 0f, 8f, 8f, 0f, 8f, 8f, 0f, 8f, 4f, 0f, 0.27663f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 0.035f, 0f },
			new[] { 8f, 8f, 8f, 8f, 8f, 4f, 8f, 4f, 4f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 8f, 4f, 8f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 4f, 0f, 1f, 1f, 1f, 1f, 0.93f, 0f, 0.93f, 4f, 0f, 0.93f, 0.07f, 0.93f, 0.07f, 0f, 0f, 0f },
			new[] { 8f, 4f, 0f, 4f, 4f, 0f, 4f, 4f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0.965f, 0f, 1f, 1f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.93f, 0f, 0.93f },
			new[] { 0f, 8f, 8f, 0f, 8f, 4f, 0f, 4f, 4f, 0f, 0.27663f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 3f, 0.19322f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 0.965f, 0f, 1f, 1f, 0f },
			new[] { 8f, 4f, 4f, 4f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.93f, 0f, 0.93f },
			new[] { 0f, 8f, 4f, 0f, 4f, 4f, 0f, 0f, 0f, 0f, 0.19322f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 2f, 0f, 0f, 1f, 0.035f, 0f, 0f, 0.035f, 1f, 1f, 4f, 0.19322f, 1f, 1f, 1f, 1f, 0.93f, 0.19322f, 0.93f },
			new[] { 8f, 4f, 4f, 4f, 4f, 4f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0.035f, 1f, 4f, 0f, 1f, 0.07f, 1f, 0.07f, 0.93f, 0f, 0.93f },
		};
		// END JOIN GOLDEN

		private static void Assert(bool ok, string msg)
		{
			if (!ok) throw new Exception(msg);
		}

		/// <summary>One square's answer, encoded as the model's golden_row: the 9 depths, the plan's sizes, the outline's rectangles
		/// after their count, the lip polygons (each its point count, then x, z pairs) after theirs.</summary>
		private static List<float> Answer(int[] n9, float[] lineScratch, List<float[]> lips)
		{
			int nw = n9[0], n = n9[1], ne = n9[2], w = n9[3], d = n9[4], e = n9[5], sw = n9[6], s = n9[7], se = n9[8];
			RM_PitReliefMath.StepPlan p = RM_PitReliefMath.PlanStep(d, n, s, w, e, nw, ne, 0f);
			var v = new List<float>(64);
			foreach (int k in n9) v.Add(k);
			v.AddRange(new[] { p.T, p.L, p.R, p.Lt, p.Rt, p.HvL, p.HvR, p.CnwW, p.CnwH, p.CneW, p.CneH,
				p.WgW, p.WgWh, p.WgE, p.WgEh, p.WgNW, p.WgNWw, p.WgNE, p.WgNEw });
			int nl = RM_PitReliefMath.JoinLines(d, n, s, w, e, nw, ne, sw, se, lineScratch);
			v.Add(nl);
			for (int i = 0; i < 4 * nl; i++) v.Add(lineScratch[i]);
			RM_PitReliefMath.JoinLips(d, n, s, w, e, nw, ne, sw, se, p, lips);
			v.Add(lips.Count);
			foreach (float[] q in lips)
			{
				v.Add(q.Length / 2);
				v.AddRange(q);
			}
			return v;
		}

		private static float Signed(float[] xz)
		{
			float a = 0f;
			int n = xz.Length / 2;
			for (int i = 0; i < n; i++)
			{
				int j = (i + 1) % n;
				a += xz[2 * i] * xz[2 * j + 1] - xz[2 * j] * xz[2 * i + 1];
			}
			return a * 0.5f;
		}

		public static void Run(Action<string, Action> Case)
		{
			Case("PitEdge_joins_match_the_model", () =>
			{
				Assert(JoinGolden.Length > 400, "can-fail: the join golden is filled (" + JoinGolden.Length + " squares)");
				float[] lines = new float[32];
				var lips = new List<float[]>();
				int wedges = 0, cornerSquares = 0;
				foreach (float[] g in JoinGolden)
				{
					int[] n9 = new int[9];
					for (int i = 0; i < 9; i++) n9[i] = (int)g[i];
					List<float> got = Answer(n9, lines, lips);
					string at = "n9 " + string.Join(",", n9);
					Assert(got.Count == g.Length, "can-fail: " + at + ": " + got.Count + " numbers, the model " + g.Length
						+ " (a line or lip piece more or fewer)");
					for (int i = 0; i < g.Length; i++)
					{
						Assert(Math.Abs(got[i] - g[i]) < 1e-4f, "can-fail: " + at + ": number " + i + " = " + got[i] + ", the model " + g[i]);
					}
					if (g[9 + 11] > 0f || g[9 + 13] > 0f || g[9 + 15] > 0f || g[9 + 17] > 0f) wedges++;
					for (int i = 0; i < (int)g[28]; i++)
					{
						if (Math.Abs(g[29 + 4 * i + 2] - g[29 + 4 * i] - RM_PitReliefMath.EdgeLine) < 1e-5f
							&& Math.Abs(g[29 + 4 * i + 3] - g[29 + 4 * i + 1] - RM_PitReliefMath.EdgeLine) < 1e-5f) cornerSquares++;
					}
				}
				Assert(wedges > 0 && cornerSquares > 0, "can-fail: the golden reaches the foot wedges (" + wedges + ") and the corner squares ("
					+ cornerSquares + ")");
			});
			Case("PitEdge_one_notch_corner_stays_clear_of_lips", () =>
			{
				var lips = new List<float[]>();
				foreach (bool east in new[] { false, true })
				{
					int w = east ? 2 : 3, e = east ? 3 : 2;
					int nw = east ? 2 : 1, ne = east ? 1 : 2;
					var p = RM_PitReliefMath.PlanStep(2, 3, 2, w, e, nw, ne, 0f);
					RM_PitReliefMath.JoinLips(2, 3, 2, w, e, nw, ne, 2, 2, p, lips);
					float x = east ? 0.98f : 0.02f;
					Assert(!lips.Exists(q => WaterLookChecks.Inside(q, x, 0.92f)),
						"the lip covers the one-notch corner face");
					Assert(lips.Exists(q => WaterLookChecks.Inside(q, x, 0.88f)),
						"the lip leaves a gap below the corner face");
				}
			});
			// a polygon wound the other way is culled by the GPU and draws nothing (live 2026-11-25: the east walls drew dry)
			Case("PitEdge_lips_and_wedges_wind_as_the_floor", () =>
			{
				var lips = new List<float[]>();
				var polys = new List<float[]>();
				var kinds = new List<int>();
				int read = 0;
				foreach (float[] g in JoinGolden)
				{
					int nw = (int)g[0], n = (int)g[1], ne = (int)g[2], w = (int)g[3], d = (int)g[4], e = (int)g[5], sw = (int)g[6], s = (int)g[7], se = (int)g[8];
					RM_PitReliefMath.StepPlan p = RM_PitReliefMath.PlanStep(d, n, s, w, e, nw, ne, 0f);
					RM_PitReliefMath.JoinLips(d, n, s, w, e, nw, ne, sw, se, p, lips);
					polys.Clear();
					kinds.Clear();
					RM_PitReliefMath.ReliefFaces(p, polys, kinds);
					foreach (float[] q in lips)
					{
						read++;
						Assert(Signed(q) < 0f, "can-fail: a lip piece winds the other way at n9 " + string.Join(",", nw, n, ne, w, d, e, sw, s, se));
					}
					foreach (float[] q in polys)
					{
						read++;
						Assert(Signed(q) < 0f, "can-fail: a face winds the other way at n9 " + string.Join(",", nw, n, ne, w, d, e, sw, s, se));
					}
				}
				Assert(read > 700, "can-fail: the winding sweep read the pieces (" + read + "; 778 when written)");
			});
		}
	}
}
