using Unity.Collections;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Rivers
{
	/// <summary>
	/// RIVER_WEIR_ART_JUDGE_CODEX_SQUINTS fix 8 (owner card 2026-10-17: "Commission REVIEW.md items 3,4,6,7,8,9,10 in four
	/// styles; judged in game"): a line of stakes reads as one levee. Each stake prints its lamp post (in its look) and the
	/// earth-and-crib ridge span to an east or north neighbour stake (RM_RiverMath.StakeOwnsRidge: every touching pair once).
	/// Spans are RM_BankStakeRidge_h / _v beside the look's post texture; a neighbour appearing or leaving re-prints the
	/// stakes west and south of it, which own the spans toward it.
	/// </summary>
	public class RM_Building_BankStake : Building
	{
		public override void SpawnSetup(Map map, bool respawningAfterLoad)
		{
			base.SpawnSetup(map, respawningAfterLoad);
			DirtyOwners(map);
		}

		public override void DeSpawn(DestroyMode mode = DestroyMode.Vanish)
		{
			Map map = Map;
			base.DeSpawn(mode);
			if (map != null)
			{
				DirtyOwners(map);
			}
		}

		private void DirtyOwners(Map map)
		{
			foreach (IntVec3 c in new[] { Position + IntVec3.West, Position + IntVec3.South })
			{
				if (c.InBounds(map))
				{
					map.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Things);
				}
			}
		}

		private bool IsStakeAt(int x, int z)
		{
			IntVec3 c = new IntVec3(x, 0, z);
			return Map != null && c.InBounds(Map) && c.GetFirstThing(Map, def) != null;
		}

		public override void Print(SectionLayer layer)
		{
			Graphic g = Graphic;
			if (g == null || def.dontPrint)
			{
				base.Print(layer);
				return;
			}
			Vector3 center = this.TrueCenter();
			string basePath = StyleDef?.graphicData?.texPath ?? def.graphicData?.texPath;
			Vector3 ridgeAt = center;
			ridgeAt.y -= Altitudes.AltInc * 0.2f;   // spans under every post
			if (basePath != null)
			{
				if (RM_RiverMath.StakeOwnsRidge(Position.x, Position.z, 1, 0, IsStakeAt))
				{
					Material h = RM_WeirArt.Mat(basePath + "Ridge_h", ShaderDatabase.Cutout);
					if (h != null)
					{
						Printer_Plane.PrintPlane(layer, ridgeAt + new Vector3(0.5f, 0f, 0f),
							new Vector2(RM_RiverMath.StakeRidgeHSize[0], RM_RiverMath.StakeRidgeHSize[1]), h);
					}
				}
				if (RM_RiverMath.StakeOwnsRidge(Position.x, Position.z, 0, 1, IsStakeAt))
				{
					Material v = RM_WeirArt.Mat(basePath + "Ridge_v", ShaderDatabase.Cutout);
					if (v != null)
					{
						Printer_Plane.PrintPlane(layer, ridgeAt + new Vector3(0f, 0f, 0.5f),
							new Vector2(RM_RiverMath.StakeRidgeVSize[0], RM_RiverMath.StakeRidgeVSize[1]), v);
					}
				}
			}
			Printer_Plane.PrintPlane(layer, center + new Vector3(0f, 0f, RM_RiverMath.StakePostLift),
				new Vector2(RM_RiverMath.StakePostSize, RM_RiverMath.StakePostSize), g.MatAt(Rot4.North, this));
		}
	}

	/// <summary>
	/// Rope ferry (owner card 3, 2026-10-03: ferry included). Two posts on opposite banks string a
	/// rope between them when the straight line crosses moving water; every cell on the line is exempt
	/// from the carry (and stops drift there - the rope catches it). Drafted colonists cross along
	/// the rope; undrafted ones do too while ferryRopeGuidesColonists is on (RM_RopePathing zeroes
	/// the water's undrafted perceived cost on rope cells, so the rope reads as a crossing).
	/// </summary>
	[StaticConstructorOnStartup]
	public class RM_Building_FerryPost : Building
	{
		private RM_Building_FerryPost partner;

		public RM_Building_FerryPost Partner => partner != null && partner.Spawned && partner.Map == Map ? partner : null;

		public override void SpawnSetup(Map map, bool respawningAfterLoad)
		{
			base.SpawnSetup(map, respawningAfterLoad);
			if (!respawningAfterLoad)
			{
				TryPair();
			}
			map.GetComponent<RM_MapComponent_RiverCurrent>()?.MarkWorksDirty();
		}

		public override void DeSpawn(DestroyMode mode = DestroyMode.Vanish)
		{
			Map map = Map;
			if (partner != null && partner.partner == this)
			{
				partner.partner = null;
			}
			partner = null;
			base.DeSpawn(mode);
			map?.GetComponent<RM_MapComponent_RiverCurrent>()?.MarkWorksDirty();
		}

		/// <summary>Pair with the nearest unpaired post whose line crosses moving water.</summary>
		public bool TryPair()
		{
			if (Partner != null || Map == null)
			{
				return Partner != null;
			}
			RM_Building_FerryPost best = null;
			float bestDist = float.MaxValue;
			foreach (Thing t in Map.listerThings.ThingsOfDef(def))
			{
				if (!(t is RM_Building_FerryPost other) || other == this || other.Partner != null)
				{
					continue;
				}
				float d = other.Position.DistanceTo(Position);
				if (d > RM_RiversSettings.ferryMaxSpan || d >= bestDist || !LineCrossesWater(Position, other.Position))
				{
					continue;
				}
				best = other;
				bestDist = d;
			}
			if (best == null)
			{
				return false;
			}
			partner = best;
			best.partner = this;
			Map.GetComponent<RM_MapComponent_RiverCurrent>()?.MarkWorksDirty();
			return true;
		}

		private bool LineCrossesWater(IntVec3 a, IntVec3 b)
		{
			foreach (IntVec3 c in GenSight.PointsOnLineOfSight(a, b))
			{
				if (RM_RiverWorks.IsWaterCell(Map, c))
				{
					return true;
				}
			}
			return false;
		}

		public void AddRopeCells(HashSet<int> into)
		{
			RM_Building_FerryPost p = Partner;
			if (p == null || !RM_RiversSettings.ferryEnabled)
			{
				return;
			}
			foreach (IntVec3 c in GenSight.PointsOnLineOfSight(Position, p.Position))
			{
				if (c.InBounds(Map))
				{
					into.Add(Map.cellIndices.CellToIndex(c));
				}
			}
		}

		// RIVER_WEIR_ART_JUDGE_CODEX_SQUINTS fix 9 (owner commission 2026-10-17): the rope is drawn, post to post, as the
		// RM_FerryRope strip under the posts (at item altitude, so pawns crossing on it draw over it), once, by the post
		// with the lower thing id.
		// FERRYROPE_FIX_VANISHES_OFFSCREEN_OWNER: the rope (up to ferryMaxSpan cells) was PRINTED into the owner post's
		// map section, and MapDrawer draws only visible sections, so it vanished whenever the owner's section was off
		// screen though the river and the far post were in view. It is now drawn every frame from DrawAt; the def is
		// MapMeshAndRealTime (the post itself stays printed) with drawOffscreen, so the dynamic draw manager does not cull
		// it by the post's own cell. Pairing and unpairing need no re-print: the next frame reads Partner.
		private const float RopeWidth = 0.3f;
		private static Material ropeMat;

		protected override void DrawAt(Vector3 drawLoc, bool flip = false)
		{
			base.DrawAt(drawLoc, flip);
			RM_Building_FerryPost p = Partner;
			if (p == null || !RM_RiversSettings.ferryEnabled || thingIDNumber > p.thingIDNumber)
			{
				return;
			}
			if (ropeMat == null)
			{
				ropeMat = MaterialPool.MatFrom("Things/Building/FlowWorks/Rivers/RM_FerryRope", ShaderDatabase.Transparent);
			}
			Vector3 a = this.TrueCenter(), b = p.TrueCenter();
			RM_RiverMath.RopePlane(a.x, a.z, b.x, b.z, out float cx, out float cz, out float len, out float rot);
			Vector3 center = new Vector3(cx, AltitudeLayer.Item.AltitudeFor(), cz);
			// The section printer turned the plane by -rot radians in x-z; Quaternion.AngleAxis(rot, up) is the same turn.
			Matrix4x4 m = Matrix4x4.TRS(center, Quaternion.AngleAxis(rot, Vector3.up), new Vector3(len, 1f, RopeWidth));
			Graphics.DrawMesh(MeshPool.plane10, m, ropeMat, 0);
		}

		public override void DrawExtraSelectionOverlays()
		{
			base.DrawExtraSelectionOverlays();
			RM_Building_FerryPost p = Partner;
			if (p != null)
			{
				GenDraw.DrawLineBetween(this.TrueCenter(), p.TrueCenter());
			}
		}

		public override string GetInspectString()
		{
			string s = base.GetInspectString();
			string mine = Partner != null ? "Rope strung to the post across the river." : "No rope: build a second ferry post across moving water within "
				+ RM_RiversSettings.ferryMaxSpan + " cells.";
			return s.NullOrEmpty() ? mine : s + "\n" + mine;
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_References.Look(ref partner, "ferryPartner");
		}
	}

	/// <summary>
	/// The stake-line levee (owner card, 2026-10-03). Vanilla already refuses floodwater into any
	/// edifice cell (Flood.CanFloodSpreadInto: FoundationAt / GetEdifice), so a continuous line of
	/// RM_BankStake holds a SeasonalFlood with no code; a gap leaks. This patch exists only for the
	/// OFF setting: with stakeLineLevee off, a stake cell is let through when nothing else blocks it.
	/// </summary>
	[StaticConstructorOnStartup]
	public static class RM_RiverWorksHarmony
	{
		static RM_RiverWorksHarmony()
		{
			Harmony h = new Harmony("mandrake.rm.flowworks.rivers");
			MethodInfo target = AccessTools.Method(typeof(Flood), "CanFloodSpreadInto");
			if (target == null)
			{
				Log.Warning("[FlowWorks Rivers] Flood.CanFloodSpreadInto not found; the levee-off setting does nothing.");
				return;
			}
			h.Patch(target, postfix: new HarmonyMethod(typeof(RM_RiverWorksHarmony), nameof(LeveePostfix)));
			RM_RopePathing.Patch(h);
		}

		private static MethodInfo potentially;

		public static void LeveePostfix(Flood __instance, IntVec3 cell, ref bool __result)
		{
			if (__result || RM_RiversSettings.stakeLineLevee || !RM_RiversSettings.WorksActive)
			{
				return;
			}
			Map map = __instance.Map;
			Building ed = map != null ? cell.GetEdifice(map) : null;
			if (ed == null || ed.def != RM_RiverWorksDefOf.RM_BankStake || map.terrainGrid.FoundationAt(cell) != null)
			{
				return;
			}
			if (potentially == null)
			{
				potentially = AccessTools.Method(typeof(Flood), "CanFloodPotentiallySpreadInto");
			}
			if (potentially != null && (bool)potentially.Invoke(__instance, new object[] { cell }))
			{
				__result = true;
			}
		}
	}

	/// <summary>
	/// Ferry rope for undrafted colonists (taken over 2026-10-05; slice 2 left it as a known limit).
	/// 1.6 keeps the undrafted perceived terrain cost in PerceptualSource.costUndrafted, filled from
	/// TerrainDef.extraNonDraftedPerceivedPathCost in ComputeAll and re-read per changed cell in
	/// UpdateIncrementally (RimSage, decompiled 1.6). A postfix on both zeroes it on rope cells, so
	/// an everyday job routes along the rope instead of round to a bridge. The real move cost (the
	/// water's pathCost) is untouched; only the reluctance goes. RM_MapComponent_RiverCurrent
	/// notifies the path grid whenever the rope set or this setting changes.
	/// </summary>
	public static class RM_RopePathing
	{
		private static AccessTools.FieldRef<PerceptualSource, Map> mapRef;

		private static AccessTools.FieldRef<PerceptualSource, NativeArray<ushort>> undraftedRef;

		public static bool Active => RM_RiversSettings.WorksActive && RM_RiversSettings.ferryEnabled
			&& RM_RiversSettings.ferryRopeGuidesColonists;

		public static void Patch(Harmony h)
		{
			MethodInfo all = AccessTools.Method(typeof(PerceptualSource), "ComputeAll");
			MethodInfo inc = AccessTools.Method(typeof(PerceptualSource), "UpdateIncrementally");
			if (all == null || inc == null || AccessTools.Field(typeof(PerceptualSource), "costUndrafted") == null
				|| AccessTools.Field(typeof(PerceptualSource), "map") == null)
			{
				Log.Warning("[FlowWorks Rivers] PerceptualSource members not found; undrafted colonists will not use ferry ropes.");
				return;
			}
			mapRef = AccessTools.FieldRefAccess<PerceptualSource, Map>("map");
			undraftedRef = AccessTools.FieldRefAccess<PerceptualSource, NativeArray<ushort>>("costUndrafted");
			HarmonyMethod post = new HarmonyMethod(typeof(RM_RopePathing), nameof(ApplyRope));
			h.Patch(all, postfix: post);
			h.Patch(inc, postfix: post);
		}

		public static void ApplyRope(PerceptualSource __instance)
		{
			if (!Active || mapRef == null)
			{
				return;
			}
			Map map = mapRef(__instance);
			HashSet<int> rope = map?.GetComponent<RM_MapComponent_RiverCurrent>()?.RopeIndicesNoRebuild;
			if (rope == null || rope.Count == 0)
			{
				return;
			}
			NativeArray<ushort> cost = undraftedRef(__instance);
			foreach (int i in rope)
			{
				if (i >= 0 && i < cost.Length)
				{
					cost[i] = 0;
				}
			}
		}

		/// <summary>Proof read: the undrafted perceived cost the path grid holds for a cell.</summary>
		public static int UndraftedCostAt(Map map, IntVec3 c)
		{
			PerceptualSource src = PerceptualSourceOf(map);
			if (src == null || undraftedRef == null)
			{
				return -1;
			}
			return undraftedRef(src)[map.cellIndices.CellToIndex(c)];
		}

		private static PerceptualSource PerceptualSourceOf(Map map)
		{
			PathFinderMapData data = map?.pathFinder?.MapData;
			if (data == null)
			{
				return null;
			}
			foreach (System.Reflection.FieldInfo f in AccessTools.GetDeclaredFields(typeof(PathFinderMapData)))
			{
				if (f.FieldType == typeof(PerceptualSource))
				{
					return f.GetValue(data) as PerceptualSource;
				}
			}
			return null;
		}
	}
}
