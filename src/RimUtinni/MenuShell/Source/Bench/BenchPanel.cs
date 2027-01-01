// BenchPanel: all settings of the chosen bill, at the right of the list. The choices themselves (who may work, where the product goes, the
// whole filter) come from the game's own bill dialog, so what another mod changes there reaches this panel too.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimUtinni.MenuShell
{
	internal sealed class BenchPanel
	{
		private const int FewThings = 6;
		private const float Line = 26f, Strip = 40f;

		private static readonly Func<IEnumerable<SpecialThingFilterDef>> hiddenFilters =
			AccessTools.MethodDelegate<Func<IEnumerable<SpecialThingFilterDef>>>(AccessTools.PropertyGetter(typeof(Dialog_BillConfig), "HiddenSpecialThingFilters"));

		private Bill bill;
		private Window dialogWindow;
		private Dialog_BillConfig dialog;  // never shown: it answers what the game would offer
		private ThingFilterUI.UIState filterState = new ThingFilterUI.UIState();
		private List<ThingDef> few;        // the things it can be made from, when they are few
		private List<string> fixedParts = new List<string>();
		private bool anyChoice, wholeFilter, paneIsForeign, parts;
		private string about, nameBuffer, countBuffer, targetBuffer, unpauseBuffer, counting;
		private int lastCount, lastTarget, lastUnpause;
		private long readAt = -1;
		private Vector2 scroll;
		private float high = 600f;
		private bool changed;

		internal static float RollBy;  // of a test, which has no wheel

		internal void Top()
		{
			scroll = Vector2.zero;
		}

		private void Take(Bill b)
		{
			bill = b;
			scroll = Vector2.zero;
			wholeFilter = false;
			filterState = new ThingFilterUI.UIState();
			nameBuffer = countBuffer = targetBuffer = unpauseBuffer = counting = null;
			readAt = -1;
			dialogWindow = null;
			if (b is Bill_Production)
			{
				try
				{
					dialogWindow = BenchHost.GetDialog.Invoke(b, null) as Window;
				}
				catch (Exception e)
				{
					Log.WarningOnce("[RimUtinni.MenuShell] the game's dialog for a bill could not be made: " + (e.InnerException ?? e), 771200435);
				}
			}
			dialog = dialogWindow as Dialog_BillConfig;
			RecipeDef r = b.recipe;
			paneIsForeign = dialog != null && (AccessTools.Method(dialog.GetType(), BenchHost.Pane.Name).DeclaringType != typeof(Dialog_BillConfig) || BenchHost.Others(BenchHost.Pane).Count > 0);
			anyChoice = r.ingredients.Any(i => !i.IsFixedIngredient);
			// cloth and food are not parts
			parts = !r.ingredients.Any(i => !i.IsFixedIngredient && i.filter.AllowedThingDefs.Any(d => d.IsStuff || d.IsIngestible));
			fixedParts = r.ingredients.Where(i => i.IsFixedIngredient && !i.filter.Summary.NullOrEmpty()).Select(i => r.IngredientValueGetter.BillRequirementsDescription(r, i)).ToList();
			few = null;
			if (anyChoice && r.fixedIngredientFilter != null)
			{
				List<ThingDef> all = r.fixedIngredientFilter.AllowedThingDefs.Where(d => r.ingredients.Any(i => !i.IsFixedIngredient && i.filter.Allows(d))).Take(FewThings + 1).ToList();
				if (all.Count > 0 && all.Count <= FewThings)
				{
					few = all;
				}
			}
			about = About(b);
		}

		private static string About(Bill b)
		{
			RecipeDef r = b.recipe;
			var s = new StringBuilder();
			if (!r.description.NullOrEmpty())
			{
				s.AppendLine(r.description).AppendLine();
			}
			s.AppendLine("WorkAmount".Translate() + ": " + r.WorkAmountTotal(null).ToStringWorkAmount());
			if (ModsConfig.BiotechActive && r.products.Count == 1 && r.products[0].thingDef.IsApparel)
			{
				s.AppendLine("WearableBy".Translate() + ": " + r.products[0].thingDef.apparel.developmentalStageFilter.ToCommaList().CapitalizeFirst());
			}
			if (b is Bill_Mech m)
			{
				s.AppendLine("GestationCycles".Translate() + ": " + r.gestationCycles);
				ThingDef mech = m.Gestator?.GestatingMech?.def ?? r.ProducedThingDef;
				if (mech != null)
				{
					s.AppendLine("Bandwidth".Translate() + ": " + mech.GetStatValueAbstract(StatDefOf.BandwidthCost));
				}
				if (!r.mechResurrection && r.ProducedThingDef != null)
				{
					s.AppendLine(Find.ActiveLanguageWorker.Pluralize(ThingDefOf.Wastepack.LabelCap) + " " + "ThingsProduced".Translate() + ": "
						+ (int)r.ProducedThingDef.GetStatValueAbstract(StatDefOf.WastepacksPerRecharge) * r.ProducedThingDef.GetStatValueAbstract(StatDefOf.BandwidthCost));
				}
			}
			s.AppendLine("BillRequires".Translate() + ":");
			foreach (IngredientCount i in r.ingredients.OrderByDescending(x => x.CountFor(r)))
			{
				if (!i.filter.Summary.NullOrEmpty())
				{
					s.AppendLine(" - " + r.IngredientValueGetter.BillRequirementsDescription(r, i));
				}
			}
			string extra = r.IngredientValueGetter.ExtraDescriptionLine(r);
			if (extra != null)
			{
				s.AppendLine().AppendLine(extra);
			}
			if (!r.skillRequirements.NullOrEmpty())
			{
				s.AppendLine().AppendLine("MinimumSkills".Translate()).AppendLine(r.MinSkillString);
			}
			return s.ToString().TrimEndNewlines();
		}

		/// <summary>Draws the settings. True when he changed one.</summary>
		internal bool Draw(Rect r, BillFacts f, BenchBoard board)
		{
			if (bill != f.bill)
			{
				Take(f.bill);
			}
			changed = false;
			Widgets.DrawMenuSection(r);
			Rect all = r.ContractedBy(2f);
			var body = new Rect(all.x, all.y, all.width, all.height - Strip);
			bool tall = high > body.height;
			var view = new Rect(0f, 0f, body.width - (tall ? 16f : 0f), Mathf.Max(high, body.height - 1f));
			BenchSpots.Mark("panel", body);
			scroll.y += RollBy;
			RollBy = 0f;
			Widgets.BeginScrollView(body, ref scroll, view);
			float x = 14f, w = view.width - (tall ? 24f : 28f), y = 10f;
			BenchLook.Heading(new Rect(x, y, w + 8f, 24f), f.name, BenchLook.C("accent"));
			BenchLook.Tip(new Rect(x, y, w, 24f), f.name);
			y += 32f;
			Parts(x, ref y, w);
			Who(x, ref y, w);
			if (f.make != null)
			{
				Name(f.make, x, ref y, w);
			}
			Skill(x, ref y, w);
			if (f.make != null)
			{
				HowOften(f, x, ref y, w);
				Where(f.make, x, ref y, w);
				Style(f.make, x, ref y, w);
				OfOtherMods(f.make, x, ref y, w);
			}
			Head("RUT_Bench_About".Translate(), x, ref y, w);
			if (bill.recipe.products.Count == 1)
			{
				ThingDef d = bill.recipe.products[0].thingDef;
				Widgets.InfoCardButton(x + w - 24f, y - 26f, d, GenStuff.DefaultStuffFor(d));
			}
			float h = BenchLook.High(about, w);
			BenchLook.Words(new Rect(x, y, w, h + 2f), about, BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.UpperLeft, true);
			y += h + 12f;
			Widgets.EndScrollView();
			if (BenchLook.Paints && tall && scroll.y + body.height < high - 2f)
			{
				GUI.DrawTexture(new Rect(body.x, body.yMax - 34f, body.width - 16f, 34f), BenchLook.Tex("fade"));
			}
			if (Event.current.type == EventType.Layout)
			{
				high = y;
			}
			Keys(new Rect(all.x, all.yMax - Strip, all.width, Strip), f, board);
			return changed;
		}

		private static void Head(string label, float x, ref float y, float w, string right = null)
		{
			y += 6f;  // air above each group
			BenchLook.Words(new Rect(x, y, w, 24f), label, BenchLook.C("quiet"));
			if (right != null)
			{
				BenchLook.Words(new Rect(x, y, w, 24f), right, BenchLook.C("ink"), false, GameFont.Small, TextAnchor.UpperRight);
			}
			y += 26f;
		}

		// ------------------------------------------------------------------------------------------------ what it is made from
		private void Parts(float x, ref float y, float w)
		{
			if (paneIsForeign)
			{
				// a dialog with its own pane (a mech gestator, a bill of another mod) draws it here as it draws it there
				object[] args = { x, y, w, anyChoice ? 300f : 60f };
				BenchHost.Pane.Invoke(dialog, args);
				y = Mathf.Max((float)args[1], y + (anyChoice ? 300f : 60f)) + 8f;
				if (bill.billStack.billGiver is Building_MechGestator g && g.ActiveBill == bill)
				{
					y += 130f;
				}
				return;
			}
			if (fixedParts.Count > 0)
			{
				Head("RUT_Bench_ItTakes".Translate(), x, ref y, w);
				foreach (string p in fixedParts)
				{
					BenchLook.Words(new Rect(x + 4f, y, w - 4f, 22f), p, BenchLook.C("ink"));
					y += 22f;
				}
				y += 8f;
			}
			if (anyChoice)
			{
				Head((parts ? "RUT_Bench_TakeFrom" : "RUT_Bench_MakeFrom").Translate(), x, ref y, w);
				var production = bill as Bill_Production;
				bool fitted = production == null || production.GetSlotGroup() == null || bill.recipe.WorkerCounter.CanPossiblyStore(production, production.GetSlotGroup());
				if (few != null && !wholeFilter)
				{
					for (int i = 0; i < few.Count; i++)
					{
						bool on = bill.ingredientFilter.Allows(few[i]);
						if (BenchLook.Check(BenchSpots.Mark("take" + i, new Rect(x, y, w, Line)), few[i].LabelCap, ref on, few[i].LabelCap + "\n\n" + few[i].description, few[i]))
						{
							bill.ingredientFilter.SetAllow(few[i], on);
							changed = true;
						}
						y += Line;
					}
				}
				else
				{
					var rect = new Rect(x - 6f, y, w + 12f, 250f);
					BenchSpots.Mark("filter", rect);
					ThingFilterUI.DoThingFilterConfigWindow(rect, filterState, bill.ingredientFilter, bill.recipe.fixedIngredientFilter, 4, null, hiddenFilters().ConcatIfNotNull(bill.recipe.forceHiddenSpecialFilters),
						false, false, false, bill.recipe.GetPremultipliedSmallIngredients(), bill.Map);
					y += 256f;
				}
				if (few != null)
				{
					if (BenchLook.Key(BenchSpots.Mark("wholeFilter", new Rect(x, y + 2f, w, 28f)), (wholeFilter ? "RUT_Bench_FilterLess" : "RUT_Bench_FilterMore").Translate(), "RUT_Bench_FilterTip".Translate()))
					{
						wholeFilter = !wholeFilter;
						SoundDefOf.Click.PlayOneShotOnCamera();
					}
					y += 34f;
				}
				if (fitted && production != null && production.GetSlotGroup() != null && !bill.recipe.WorkerCounter.CanPossiblyStore(production, production.GetSlotGroup()))
				{
					Messages.Message("MessageBillValidationStoreZoneInsufficient".Translate(bill.LabelCap, bill.billStack.billGiver.LabelShort.CapitalizeFirst(), SlotGroup.GetGroupLabel(production.GetSlotGroup())),
						bill.billStack.billGiver as Thing, MessageTypeDefOf.RejectInput, false);
				}
				y += 6f;
			}
			if (bill.recipe.ingredients.Count > 0)
			{
				float now = Mathf.Min(bill.ingredientSearchRadius, 100f);
				Head((parts ? "RUT_Bench_LookWithin" : "RUT_Bench_LookWithinAny").Translate(), x, ref y, w, bill.ingredientSearchRadius >= 100f ? (string)"RUT_Bench_Everywhere".Translate() : (string)"RUT_Bench_Cells".Translate(Mathf.RoundToInt(now)));
				float got = BenchLook.Slide(BenchSpots.Mark("radius", new Rect(x, y, w, 24f)), now, 3f, 100f);
				if (!Mathf.Approximately(got, now))
				{
					bill.ingredientSearchRadius = got >= 100f ? Bill.MaxIngredientSearchRadius : got;
				}
				y += 32f;
			}
		}

		// ------------------------------------------------------------------------------------------------ who makes it
		private void Who(float x, ref float y, float w)
		{
			if (dialog == null)
			{
				return;
			}
			Head("RUT_Bench_Who".Translate(), x, ref y, w);
			bool any = bill.PawnRestriction == null && !bill.SlavesOnly && !bill.MechsOnly && !bill.NonMechsOnly;
			string anyone = (ModsConfig.BiotechActive && bill.recipe.mechanitorOnlyRecipe ? "AnyMechanitor" : "AnyWorker").Translate();
			if (BenchLook.Radio(BenchSpots.Mark("whoAny", new Rect(x, y, w, Line)), anyone, any) && !any)
			{
				bill.SetAnyPawnRestriction();
				changed = true;
			}
			y += Line;
			string some = bill.PawnRestriction != null ? "RUT_Bench_Only".Translate(bill.PawnRestriction.LabelShortCap) : bill.SlavesOnly ? "AnySlave".Translate() : bill.MechsOnly ? "AnyMech".Translate()
				: bill.NonMechsOnly ? "AnyNonMech".Translate() : "RUT_Bench_ChooseWho".Translate();
			if (BenchLook.Radio(BenchSpots.Mark("whoOne", new Rect(x, y, w, Line)), some, !any, "RUT_Bench_ChooseWhoTip".Translate(), "signDown"))
			{
				var list = ((IEnumerable<Widgets.DropdownMenuElement<Pawn>>)BenchHost.Who.Invoke(dialog, null)).Select(e => e.option).ToList();
				if (list.Count > 0)
				{
					Find.WindowStack.Add(new FloatMenu(list));
				}
			}
			y += Line + 4f;
			y += 4f;
		}

		private void Skill(float x, ref float y, float w)
		{
			if (bill.PawnRestriction == null && bill.recipe.workSkill != null && !bill.MechsOnly)
			{
				BenchLook.Words(new Rect(x, y, w, 24f), "AllowedSkillRange".Translate(bill.recipe.workSkill.label), BenchLook.C("quiet"));
				y += 22f;
				Widgets.IntRange(BenchSpots.Mark("skill", new Rect(x, y, w, 30f)), 771200436, ref bill.allowedSkillRange, 0, 20);
				BenchLook.Span(new Rect(x, y, w, 30f), bill.allowedSkillRange.min / 20f, bill.allowedSkillRange.max / 20f);
				y += 36f;
			}
		}

		private void Name(Bill_Production m, float x, ref float y, float w)
		{
			Head("RUT_Bench_Name".Translate(), x, ref y, w);
			GUI.SetNextControlName("RUT_BenchName");
			bool typing = GUI.GetNameOfFocusedControl() == "RUT_BenchName";
			if (!typing || nameBuffer == null)
			{
				nameBuffer = m.RenamableLabel;
			}
			string got = BenchLook.Field(BenchSpots.Mark("name", new Rect(x, y, w, 30f)), nameBuffer);
			if (got != nameBuffer && got.Length <= Mathf.Max(40, m.BaseLabel.Length))
			{
				nameBuffer = got;
				m.RenamableLabel = got.Trim().NullOrEmpty() || got == m.BaseLabel ? null : got;
				changed = true;
			}
			y += 40f;
		}

		// ------------------------------------------------------------------------------------------------ how often
		private static void Number(Rect r, ref int value, ref string buffer, ref int last, int step)
		{
			if (value != last)
			{
				buffer = null;  // the keys of the row changed it
			}
			Widgets.IntEntry(r, ref value, ref buffer, step);
			last = value;
		}

		private void HowOften(BillFacts f, float x, ref float y, float w)
		{
			Bill_Production m = f.make;
			Head("RUT_Bench_HowOften".Translate(), x, ref y, w);
			if (BenchLook.Key(BenchSpots.Mark("mode", new Rect(x, y, w, 30f)), m.repeatMode.LabelCap, null, false, true, "signDown"))
			{
				BillRepeatModeUtility.MakeConfigFloatMenu(m);
				changed = true;
			}
			y += 36f;
			if (m.repeatMode == BillRepeatModeDefOf.RepeatCount)
			{
				int before = m.repeatCount;
				Number(BenchSpots.Mark("count", new Rect(x, y, w, 24f)), ref m.repeatCount, ref countBuffer, ref lastCount, 1);
				if (m.repeatCount != before)
				{
					m.repeatCount = Mathf.Max(0, m.repeatCount);
					BenchBoard.CountSet(m, before);
					changed = true;
				}
				y += 32f;
			}
			else if (m.repeatMode == BillRepeatModeDefOf.TargetCount)
			{
				Target(f, m, x, ref y, w);
			}
			y += 4f;
		}

		private void Target(BillFacts f, Bill_Production m, float x, ref float y, float w)
		{
			if (readAt != BenchBoard.Reads)
			{
				readAt = BenchBoard.Reads;
				string what = m.recipe.WorkerCounter.ProductsDescription(m);
				counting = "CurrentlyHave".Translate() + ": " + f.state.a + (what.NullOrEmpty() ? "" : "\n" + "CountingProducts".Translate() + ": " + what.CapitalizeFirst());
			}
			int before = m.targetCount;
			Number(BenchSpots.Mark("target", new Rect(x, y, w, 24f)), ref m.targetCount, ref targetBuffer, ref lastTarget, m.recipe.targetCountAdjustment);
			if (m.targetCount != before)
			{
				m.targetCount = Mathf.Max(0, m.targetCount);
				m.unpauseWhenYouHave = Mathf.Max(0, m.unpauseWhenYouHave + m.targetCount - before);
				changed = true;
			}
			y += 30f;
			float h = BenchLook.High(counting, w);
			BenchLook.Words(new Rect(x, y, w, h + 2f), counting, BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.UpperLeft, true);
			y += h + 6f;
			ThingDef d = m.recipe.ProducedThingDef;
			if (d != null)
			{
				if (d.IsWeapon || d.IsApparel) Box("equipped", "IncludeEquipped", ref m.includeEquipped, x, ref y, w);
				if (d.IsApparel && d.apparel.careIfWornByCorpse) Box("tainted", "IncludeTainted", ref m.includeTainted, x, ref y, w);
				ISlotGroup from = m.GetIncludeSlotGroup();
				if (BenchLook.Key(BenchSpots.Mark("countFrom", new Rect(x, y, w, 30f)), from == null ? "IncludeFromAll".Translate() : "IncludeSpecific".Translate(SlotGroup.GetGroupLabel(from)), null, false, true, "signDown"))
				{
					var list = new List<FloatMenuOption> { new FloatMenuOption("IncludeFromAll".Translate(), () => m.SetIncludeGroup(null)) };
					Places(ref list, "IncludeSpecific".Translate(), g => m.SetIncludeGroup(g));
					Find.WindowStack.Add(new FloatMenu(list));
					changed = true;
				}
				y += 36f;
				if (m.recipe.products.Any(p => p.thingDef.useHitPoints))
				{
					Widgets.FloatRange(BenchSpots.Mark("hp", new Rect(x, y, w, 30f)), 771200437, ref m.hpRange, 0f, 1f, "HitPoints", ToStringStyle.PercentZero);
					BenchLook.Span(new Rect(x, y, w, 30f), m.hpRange.min, m.hpRange.max);
					m.hpRange.min = Mathf.Round(m.hpRange.min * 100f) / 100f;
					m.hpRange.max = Mathf.Round(m.hpRange.max * 100f) / 100f;
					y += 34f;
				}
				if (d.HasComp(typeof(CompQuality)))
				{
					Widgets.QualityRange(BenchSpots.Mark("quality", new Rect(x, y, w, 30f)), 771200438, ref m.qualityRange);
					BenchLook.Span(new Rect(x, y, w, 30f), (int)m.qualityRange.min / (QualityUtility.QualityCount - 1f), (int)m.qualityRange.max / (QualityUtility.QualityCount - 1f));
					y += 34f;
				}
				if (d.MadeFromStuff) Box("allowedStuff", "LimitToAllowedStuff", ref m.limitToAllowedStuff, x, ref y, w);
			}
			Box("pause", "PauseWhenSatisfied", ref m.pauseWhenSatisfied, x, ref y, w);
			if (m.pauseWhenSatisfied)
			{
				BenchLook.Words(new Rect(x, y, w, 24f), "UnpauseWhenYouHave".Translate() + ":", BenchLook.C("quiet"));
				y += 24f;
				Number(BenchSpots.Mark("unpause", new Rect(x, y, w, 24f)), ref m.unpauseWhenYouHave, ref unpauseBuffer, ref lastUnpause, m.recipe.targetCountAdjustment);
				if (m.unpauseWhenYouHave >= m.targetCount)
				{
					m.unpauseWhenYouHave = m.targetCount - 1;
				}
				y += 32f;
			}
		}

		private void Box(string spot, string key, ref bool on, float x, ref float y, float w)
		{
			string label = key.Translate();
			changed |= BenchLook.Check(BenchSpots.Mark(spot, new Rect(x, y, w, Line)), label, ref on, BenchLook.Wide(label) > w - 27f ? label : null);
			y += Line + 2f;
		}

		// ------------------------------------------------------------------------------------------------ where it goes
		private void Places(ref List<FloatMenuOption> list, string prefix, Action<ISlotGroup> chosen)
		{
			if (dialog == null)
			{
				return;
			}
			object[] args = { list, prefix, chosen };
			BenchHost.Where.Invoke(dialog, args);
			list = (List<FloatMenuOption>)args[0];
		}

		private void Where(Bill_Production m, float x, ref float y, float w)
		{
			Head("RUT_Bench_Where".Translate(), x, ref y, w);
			ISlotGroup g = m.GetSlotGroup();
			string label = string.Format(m.GetStoreMode().LabelCap, g != null ? SlotGroup.GetGroupLabel(g) : "");
			if (g != null && !m.recipe.WorkerCounter.CanPossiblyStore(m, g))
			{
				label += " (" + "IncompatibleLower".Translate() + ")";
			}
			if (BenchLook.Key(BenchSpots.Mark("where", new Rect(x, y, w, 30f)), label, label, false, true, "signDown"))
			{
				var list = new List<FloatMenuOption>();
				foreach (BillStoreModeDef s in DefDatabase<BillStoreModeDef>.AllDefs.OrderBy(d => d.listOrder))
				{
					BillStoreModeDef mode = s;
					if (mode == BillStoreModeDefOf.SpecificStockpile) Places(ref list, mode.LabelCap, to => m.SetStoreMode(BillStoreModeDefOf.SpecificStockpile, to));
					else list.Add(new FloatMenuOption(mode.LabelCap, () => m.SetStoreMode(mode)));
				}
				Find.WindowStack.Add(new FloatMenu(list));
				changed = true;
			}
			y += 42f;
		}

		/// <summary>Only in a game without beliefs the game lets him choose the style of each bill.</summary>
		private void Style(Bill_Production m, float x, ref float y, float w)
		{
			ThingDef d = m.recipe.ProducedThingDef;
			if (!ModsConfig.IdeologyActive || !Find.IdeoManager.classicMode || d == null || !d.RelevantStyleCategories.Any())
			{
				return;
			}
			StyleCategoryPair global = Faction.OfPlayer.ideos.PrimaryIdeo.style.StyleForThingDef(d);
			string basic = "Basic".Translate().CapitalizeFirst(), all = "UseGlobalStyle".Translate() + " (" + (global == null ? basic : global.category.LabelCap.Resolve()) + ")";
			string label = m.globalStyle ? all : m.style == null ? basic : m.style.Category.LabelCap.Resolve() + (m.graphicIndexOverride.HasValue ? " " + (m.graphicIndexOverride.Value + 1) : "");
			Head("RUT_Bench_Style".Translate(), x, ref y, w);
			if (BenchLook.Key(BenchSpots.Mark("style", new Rect(x, y, w, 30f)), label, null, false, true, "signDown"))
			{
				void Put(ThingStyleDef s, bool g, int? i)
				{
					m.style = s;
					m.globalStyle = g;
					m.graphicIndexOverride = i;
				}
				var list = new List<FloatMenuOption>
				{
					new FloatMenuOption(all, () => Put(global?.styleDef, true, null), m.recipe.UIIconThing, m.recipe.UIIcon, global?.styleDef),
					new FloatMenuOption(basic, () => Put(null, false, null), m.recipe.UIIconThing, m.recipe.UIIcon, null, true)
				};
				foreach (StyleCategoryDef c in d.RelevantStyleCategories)
				{
					foreach (ThingDefStyle s in c.thingDefStyles.Where(t => t.ThingDef == d))
					{
						ThingStyleDef style = s.StyleDef;
						if (!(style.Graphic is Graphic_Random random))
						{
							list.Add(new FloatMenuOption(c.LabelCap, () => Put(style, false, null), m.recipe.UIIconThing, m.recipe.UIIcon, style));
							continue;
						}
						for (int n = 0; n < random.SubGraphicsCount; n++)
						{
							int i = n;
							list.Add(new FloatMenuOption(c.LabelCap + " " + (i + 1), () => Put(style, false, i), m.recipe.UIIconThing, m.recipe.UIIcon, style, false, MenuOptionPriority.Default, null, null, 0f, null, null, true, 0, i));
						}
					}
				}
				Find.WindowStack.Add(new FloatMenu(list));
			}
			y += 42f;
		}

		// ------------------------------------------------------------------------------------------------ what other mods add
		private void OfOtherMods(Bill_Production m, float x, ref float y, float w)
		{
			bool onRow = BenchHost.Others(BenchHost.Row).Count > 0, onKeys = BenchHost.Others(BenchHost.Config).Count > 0 || BenchHost.Others(BenchHost.ConfigMake).Count > 0 || BenchHost.Overrides(m, BenchHost.Config);
			bool onDialog = BenchHost.Others(BenchHost.Dialog).Count > 0 || BenchHost.Others(BenchHost.GetDialog).Count > 0 || dialogWindow != null && dialogWindow.GetType().Assembly != typeof(Bill).Assembly;
			if (!onRow && !onKeys && !onDialog)
			{
				return;
			}
			Head("RUT_Bench_Others".Translate(), x, ref y, w);
			if (onRow || onKeys)
			{
				const float row = 396f;
				BenchHost.Strip(BenchSpots.Mark("othersRow", new Rect(x, y, w, 53f)), new Vector2(row - w, 0f), new Vector2(row, 53f), true, () =>
				{
					if (onRow) m.DoInterface(0f, 0f, row, 1);
					if (onKeys) BenchHost.Config.Invoke(m, new object[] { new Rect(0f, 0f, row, 53f), Color.white });
				});
				y += 57f;
			}
			if (onDialog && dialogWindow != null)
			{
				List<string> who = BenchHost.Others(BenchHost.Dialog).Concat(BenchHost.Others(BenchHost.GetDialog)).Distinct().ToList();
				if (BenchLook.Key(BenchSpots.Mark("othersDialog", new Rect(x, y, w, 30f)), "RUT_Bench_OthersDialog".Translate(), "RUT_Bench_OthersTip".Translate(who.ToCommaList()), false, true))
				{
					Find.WindowStack.Add((Window)BenchHost.GetDialog.Invoke(m, null));
				}
				y += 40f;
			}
		}

		// ------------------------------------------------------------------------------------------------ the row of small keys
		private void Keys(Rect r, BillFacts f, BenchBoard board)
		{
			if (BenchLook.Paints)
			{
				Widgets.DrawLineHorizontal(r.x, r.y, r.width, BenchLook.C("lineDim"));
			}
			BillStack stack = board.stack;
			int at = stack.IndexOf(f.bill);
			const float size = 32f, gap = 8f;
			float x = r.x + 12f, y = r.y + 4f;
			Rect Next(string name)
			{
				Rect k = BenchSpots.Mark(name, new Rect(x, y, size, size));
				x += size + gap;
				return k;
			}
			if (BenchLook.SignKey(Next("up"), "signUp", "ReorderBillUpTip".Translate(), false, at > 0))
			{
				BenchWindow.Move(stack, at, -1);
				changed = true;
			}
			if (BenchLook.SignKey(Next("down"), "signDown", "ReorderBillDownTip".Translate(), false, at >= 0 && at < stack.Count - 1))
			{
				BenchWindow.Move(stack, at, 1);
				changed = true;
			}
			if (BenchLook.SignKey(Next("suspend"), "signPause", "SuspendBillTip".Translate(), false))
			{
				BenchBoard.Toggle(f);
				SoundDefOf.Click.PlayOneShotOnCamera();
				changed = true;
			}
			if (BenchActs.CanCopy(f.bill) && BenchLook.SignKey(Next("copy"), "signCopy", "CopyBillTip".Translate()))
			{
				BillUtility.Clipboard = f.bill.Clone();
				SoundDefOf.Tick_High.PlayOneShotOnCamera();
			}
			if (BenchLook.SignKey(Next("card"), "signInfo", "DefInfoTip".Translate()))
			{
				Find.WindowStack.Add(new Dialog_InfoCard(f.bill.recipe, f.bill.precept));
			}
		}
	}

	internal static class BenchActs
	{
		internal static readonly Func<Bill, bool> CanCopy = AccessTools.MethodDelegate<Func<Bill, bool>>(AccessTools.PropertyGetter(typeof(Bill), "CanCopy"));
	}
}
