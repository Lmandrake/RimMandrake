// BenchTabs: what the window says about the bench itself: its power and fuel, how fast one works at it, what stands by it, who can.
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimUtinni.MenuShell
{
	internal sealed class BenchTabs
	{
		private sealed class Worker
		{
			public Pawn pawn;
			public string words;
			public bool set;
		}

		private readonly Building_WorkTable table;
		private readonly CompPowerTrader power;
		private readonly CompFlickable flick;
		private readonly CompRefuelable fuel;
		private readonly CompBreakdownable broken;
		private readonly List<Worker> workers = new List<Worker>();
		private readonly List<(string label, string value, string tip, bool bad)> lines = new List<(string, string, string, bool)>();
		private Command_Toggle toggle;
		private float next, nextStop;
		private string stopped;
		private Vector2 scroll;

		internal BenchTabs(Building_WorkTable table)
		{
			this.table = table;
			power = table.GetComp<CompPowerTrader>();
			flick = table.GetComp<CompFlickable>();
			fuel = table.GetComp<CompRefuelable>();
			broken = table.GetComp<CompBreakdownable>();
		}

		internal bool HasPower => power != null;
		internal bool HasFuel => fuel != null;

		/// <summary>Why nobody can work here now, in words; null when one can.</summary>
		internal string Stopped
		{
			get
			{
				if (Time.realtimeSinceStartup > nextStop)
				{
					nextStop = Time.realtimeSinceStartup + 0.25f;
					stopped = broken != null && broken.BrokenDown ? "RUT_Bench_Broken" : flick != null && !flick.SwitchIsOn ? "RUT_Bench_SwitchedOff"
						: fuel != null && !fuel.HasFuel ? "RUT_Bench_NoFuel" : power != null && !power.PowerOn && !table.UsableForBillsAfterFueling() ? "RUT_Bench_NoPower" : null;
					stopped = stopped?.Translate();
				}
				return stopped;
			}
		}

		private static void Fact(Rect r, ref float y, string label, string value, bool bad = false, string tip = null)
		{
			var line = new Rect(r.x, y, r.width, 28f);
			if (BenchLook.Paints && !tip.NullOrEmpty() && Mouse.IsOver(line)) Widgets.DrawHighlight(line);
			BenchLook.Words(new Rect(line.x + 4f, y, 180f, 28f), label, BenchLook.C("key"), false, GameFont.Small, TextAnchor.MiddleLeft);
			BenchLook.Words(new Rect(line.x + 190f, y, line.width - 194f, 28f), value, bad ? BenchLook.C("bad") : BenchLook.C("ink"), false, GameFont.Small, TextAnchor.MiddleLeft);
			BenchLook.Tip(line, tip);
			y += 28f;
		}

		// ------------------------------------------------------------------------------------------------ power and fuel
		internal void DrawPower(Rect r)
		{
			Widgets.DrawMenuSection(r);
			Rect at = r.ContractedBy(18f);
			float y = at.y;
			if (power != null)
			{
				BenchLook.Heading(new Rect(at.x, y, at.width, 24f), "RUT_Bench_TabPower".Translate(), BenchLook.C("heading"));
				y += 32f;
				BenchLook.Lamp(at.x + 12f, y + 13f, power.PowerOn ? BenchLight.Working : BenchLight.Paused);
				BenchLook.Words(new Rect(at.x + 30f, y, at.width, 26f), power.PowerOn ? "RUT_Bench_PowerOn".Translate() : Stopped ?? "RUT_Bench_PowerOff".Translate(), BenchLook.InkOf(power.PowerOn ? BenchLight.Working : BenchLight.Paused),
					false, GameFont.Small, TextAnchor.MiddleLeft);
				y += 34f;
				Fact(at, ref y, "RUT_Bench_PowerNeeds".Translate(), "RUT_Bench_Watts".Translate(Mathf.RoundToInt(power.Props.PowerConsumption)));
				PowerNet net = power.PowerNet;
				if (net == null)
				{
					Fact(at, ref y, "RUT_Bench_Grid".Translate(), "RUT_Bench_GridNone".Translate(), true);
				}
				else
				{
					float spare = Mathf.Round(net.CurrentEnergyGainRate() / CompPower.WattsToWattDaysPerTick);
					Fact(at, ref y, "RUT_Bench_Grid".Translate(), (spare < 0 ? "RUT_Bench_GridShort" : "RUT_Bench_GridSpare").Translate(BenchRules.Whole(spare)), spare < 0);
					Fact(at, ref y, "RUT_Bench_Stored".Translate(), "RUT_Bench_WattDays".Translate(BenchRules.Whole(net.CurrentStoredEnergy())));
				}
				y += 10f;
			}
			if (flick != null)
			{
				if (toggle == null || Time.realtimeSinceStartup > next)
				{
					next = Time.realtimeSinceStartup + 0.5f;
					toggle = flick.CompGetGizmosExtra().OfType<Command_Toggle>().FirstOrDefault();  // none when the bench is not his
				}
				if (toggle != null)
				{
					bool on = toggle.isActive();
					if (BenchLook.Key(BenchSpots.Mark("power.switch", new Rect(at.x, y, 200f, 36f)), (on ? "RUT_Bench_TurnOff" : "RUT_Bench_TurnOn").Translate(), toggle.Desc))
					{
						toggle.toggleAction();
						(on ? SoundDefOf.Checkbox_TurnedOff : SoundDefOf.Checkbox_TurnedOn).PlayOneShotOnCamera();
					}
					if (on != flick.SwitchIsOn)
					{
						BenchLook.Words(new Rect(at.x + 214f, y, at.width - 214f, 36f), "RUT_Bench_FlickWaits".Translate(), BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.MiddleLeft);
					}
					y += 52f;
				}
			}
			if (fuel == null)
			{
				return;
			}
			CompProperties_Refuelable p = fuel.Props;
			BenchLook.Heading(new Rect(at.x, y, at.width, 24f), p.FuelLabel, BenchLook.C("heading"));
			y += 32f;
			Fact(at, ref y, "RUT_Bench_FuelIn".Translate(), "RUT_Bench_FuelOf".Translate(Mathf.FloorToInt(fuel.Fuel), Mathf.RoundToInt(p.fuelCapacity)), !fuel.HasFuel);
			BenchLook.Bar(new Rect(at.x + 4f, y + 4f, Mathf.Min(360f, at.width - 8f), 12f), fuel.FuelPercentOfMax);
			y += 28f;
			if (p.fuelFilter != null)
			{
				Fact(at, ref y, "RUT_Bench_Burns".Translate(), p.fuelFilter.Summary.CapitalizeFirst());
			}
			if (p.targetFuelLevelConfigurable)
			{
				Fact(at, ref y, "RUT_Bench_FuelTarget".Translate(), Mathf.RoundToInt(fuel.TargetFuelLevel).ToString());
				fuel.TargetFuelLevel = BenchLook.Slide(BenchSpots.Mark("fuel.target", new Rect(at.x + 4f, y, Mathf.Min(360f, at.width - 8f), 24f)), fuel.TargetFuelLevel, 0f, p.fuelCapacity);
				y += 34f;
			}
			if (p.showAllowAutoRefuelToggle)
			{
				BenchLook.Check(BenchSpots.Mark("fuel.auto", new Rect(at.x + 4f, y, Mathf.Min(360f, at.width), 28f)), "RUT_Bench_FuelAuto".Translate(), ref fuel.allowAutoRefuel);
			}
		}

		// ------------------------------------------------------------------------------------------------ about the bench
		private void Read()
		{
			next = Time.realtimeSinceStartup + 1f;
			lines.Clear();
			StatDef speed = table.def.AllRecipes.Select(x => x.workTableSpeedStat).FirstOrDefault(x => x != null) ?? StatDefOf.WorkTableWorkSpeedFactor;
			StatRequest asked = StatRequest.For(table);
			float v = table.GetStatValue(speed);
			lines.Add((speed.LabelCap.Resolve(), speed.ValueToString(v), speed.Worker.GetExplanationFull(asked, ToStringNumberSense.Absolute, v), v < 0.99f));
			Room room = table.GetRoom();
			lines.Add(("RUT_Bench_Room".Translate(), room == null || room.PsychologicallyOutdoors ? "RUT_Bench_Outside".Translate().RawText : room.Role?.LabelCap.Resolve() ?? "RUT_Bench_AnyRoom".Translate().RawText, null, false));
			IntVec3 cell = table.def.hasInteractionCell ? table.InteractionCell : table.Position;
			lines.Add(("RUT_Bench_Light".Translate(), table.Map.glowGrid.GroundGlowAt(cell).ToStringPercent(), null, false));
			CompAffectedByFacilities by = table.GetComp<CompAffectedByFacilities>();
			if (by != null)
			{
				List<Thing> near = by.LinkedFacilitiesListForReading;
				lines.Add(("RUT_Bench_Near".Translate(), near.Count == 0 ? "RUT_Bench_NearNone".Translate().RawText : near.GroupBy(t => t.def).Select(g => g.Key.LabelCap.Resolve() + (g.Count() > 1 ? " x" + g.Count() : "")).ToCommaList(), null, false));
			}
			if (table.def.useHitPoints)
			{
				lines.Add(("RUT_Bench_Wear".Translate(), table.HitPoints + " / " + table.MaxHitPoints, null, table.HitPoints < table.MaxHitPoints / 2));
			}
			workers.Clear();
			WorkTypeDef type = table.GetWorkgiver()?.workType;
			if (type != null)
			{
				foreach (Pawn p in table.Map.mapPawns.FreeColonistsSpawned)
				{
					if (p.WorkTypeIsDisabled(type) || p.workSettings == null)
					{
						continue;
					}
					workers.Add(new Worker { pawn = p, set = p.workSettings.WorkIsActive(type), words = p.skills == null ? "" : type.relevantSkills.Select(s => s.LabelCap.Resolve() + " " + p.skills.GetSkill(s).Level).ToCommaList() });
				}
				workers.Sort((a, b) => a.set != b.set ? (a.set ? -1 : 1) : Best(b.pawn, type).CompareTo(Best(a.pawn, type)));
			}
		}

		private static float Best(Pawn p, WorkTypeDef type) => p.skills == null ? 0f : p.skills.AverageOfRelevantSkillsFor(type);

		internal void DrawInfo(Rect r)
		{
			if (Time.realtimeSinceStartup > next || lines.Count == 0)
			{
				Read();
			}
			Widgets.DrawMenuSection(r);
			Rect at = r.ContractedBy(18f);
			var left = new Rect(at.x, at.y, Mathf.Floor(at.width * 0.56f), at.height);
			var right = new Rect(left.xMax + 20f, at.y, at.xMax - left.xMax - 20f, at.height);
			if (BenchLook.Paints)
			{
				BenchLook.Heading(new Rect(left.x, left.y, left.width, 24f), "RUT_Bench_TabInfo".Translate(), BenchLook.C("heading"));
				BenchLook.Heading(new Rect(right.x, right.y, right.width, 24f), "RUT_Bench_WhoCan".Translate(), BenchLook.C("heading"));
				Widgets.DrawBoxSolid(new Rect(left.xMax + 8f, at.y, 1f, at.height), BenchLook.C("lineDim"));
			}
			float y = left.y + 32f;
			foreach ((string label, string value, string tip, bool bad) in lines)
			{
				Fact(left, ref y, label, value, bad, tip);
			}
			y += 10f;
			string words = table.DescriptionFlavor;
			float high = Mathf.Min(BenchLook.High(words, left.width - 8f), left.yMax - y - 46f);
			BenchLook.Words(new Rect(left.x + 4f, y, left.width - 8f, high), words, BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.UpperLeft, true);
			if (BenchLook.Key(BenchSpots.Mark("info.card", new Rect(left.x, left.yMax - 34f, 200f, 34f)), "RUT_Bench_Card".Translate()))
			{
				Find.WindowStack.Add(new Dialog_InfoCard(table));
			}

			var list = new Rect(right.x, right.y + 32f, right.width, right.height - 32f);
			if (workers.Count == 0)
			{
				BenchLook.Words(list, "RUT_Bench_WhoCanNone".Translate(), BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.UpperLeft, true);
				return;
			}
			var view = new Rect(0f, 0f, list.width - 16f, Mathf.Max(workers.Count * 40f, list.height - 1f));
			Widgets.BeginScrollView(list, ref scroll, view);
			for (int i = 0; i < workers.Count; i++)
			{
				Worker w = workers[i];
				var row = new Rect(0f, i * 40f, view.width, 40f);
				if (row.yMax < scroll.y || row.y > scroll.y + list.height)
				{
					continue;
				}
				if (BenchLook.Paints)
				{
					if (Mouse.IsOver(row)) Widgets.DrawHighlight(row);
					Widgets.ThingIcon(new Rect(0f, row.y + 2f, 36f, 36f), w.pawn);
					BenchLook.Words(new Rect(44f, row.y, view.width - 44f, 21f), w.pawn.LabelShortCap, w.set ? BenchLook.C("ink") : BenchLook.C("quiet"), w.set);
					BenchLook.Words(new Rect(44f, row.y + 18f, view.width - 44f, 21f), w.set ? w.words : "RUT_Bench_NotSet".Translate(w.words).RawText, BenchLook.C("quiet"));
				}
				if (Widgets.ButtonInvisible(row))
				{
					CameraJumper.TryJump(w.pawn);
				}
			}
			Widgets.EndScrollView();
		}
	}
}
