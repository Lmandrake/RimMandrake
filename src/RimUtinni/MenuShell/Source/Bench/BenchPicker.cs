// BenchPicker: the list behind Add a bill. What can be made comes from the game's own list, with all that other mods add to it. Below it
// stands what this bench makes later, with the reason in words.
using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimUtinni.MenuShell
{
	internal sealed class BenchPicker : Window
	{
		private sealed class Line
		{
			public FloatMenuOption option;  // null: it cannot be made here yet
			public RecipeDef recipe;
			public string label, words;
			public bool lacks, asked;
		}

		private const float RowHigh = 50f, HeadHigh = 30f;
		private static readonly AccessTools.FieldRef<FloatMenuOption, Texture2D> iconOf = AccessTools.FieldRefAccess<FloatMenuOption, Texture2D>("iconTex");
		private static readonly AccessTools.FieldRef<FloatMenuOption, ThingDef> itemOf = AccessTools.FieldRefAccess<FloatMenuOption, ThingDef>("shownItem");

		private readonly BillStack stack;
		private readonly Thing giver;
		private readonly Rect beside;
		private readonly Action<Bill> added;
		private readonly List<Line> now = new List<Line>(), later = new List<Line>();
		private List<Line> shownNow, shownLater;
		private string search = "", searched;
		private Vector2 scroll;
		private bool first = true;

		public override Vector2 InitialSize => new Vector2(486f, 590f);

		/// <summary>`beside`: the key that opened it, in the whole screen's coordinates.</summary>
		public BenchPicker(BillStack stack, Func<List<FloatMenuOption>> maker, Rect beside, Action<Bill> added)
		{
			this.stack = stack;
			this.beside = beside;
			this.added = added;
			giver = stack.billGiver as Thing;
			closeOnClickedOutside = true;
			closeOnAccept = false;
			layer = WindowLayer.Super;
			soundAppear = SoundDefOf.FloatMenu_Open;
			soundClose = SoundDefOf.FloatMenu_Cancel;
			Fill(maker());
		}

		protected override void SetInitialSizeAndPosition()
		{
			BenchPlace p = BenchRules.Inside(beside.x - 18f, beside.y - InitialSize.y - 24f, InitialSize.x, InitialSize.y, UI.screenWidth, UI.screenHeight);
			if (p.y + p.h > beside.y && p.x + p.w + beside.width < UI.screenWidth - 60f)
			{
				p = BenchRules.Inside(beside.xMax + 30f, p.y, p.w, p.h, UI.screenWidth, UI.screenHeight);  // no room above the key: beside it
			}
			windowRect = new Rect(p.x, p.y, p.w, p.h);
		}

		private void Fill(List<FloatMenuOption> options)
		{
			var byName = new Dictionary<string, RecipeDef>();
			List<RecipeDef> all = giver?.def.AllRecipes ?? new List<RecipeDef>();
			foreach (RecipeDef r in all)
			{
				byName[r.LabelCap.Resolve()] = r;
			}
			foreach (FloatMenuOption o in options.OrderByDescending(x => x.Priority).ThenByDescending(x => x.orderInPriority))
			{
				if (options.Count == 1 && o.Disabled && o.Label == "NoneBrackets".Translate().RawText)
				{
					break;  // the game's way to say that there is nothing
				}
				byName.TryGetValue(o.Label, out RecipeDef r);
				now.Add(new Line { option = o, recipe = r, label = o.Label });
			}
			if (!(giver is Building))
			{
				return;  // what cannot be done to a body is a book of its own
			}
			foreach (RecipeDef r in all)
			{
				string why = WhyNot(r);
				if (why != null && !now.Any(l => l.recipe == r))
				{
					later.Add(new Line { recipe = r, label = r.LabelCap.Resolve(), words = why, lacks = true, asked = true });
				}
			}
			later.SortBy(l => l.label);
		}

		/// <summary>Why this bench does not offer the recipe; null when it offers it, or when the game hides it from him.</summary>
		private string WhyNot(RecipeDef r)
		{
			if (r.AvailableNow)
			{
				AcceptanceReport here = r.Worker.AvailableReport(giver);
				return here.Accepted && r.AvailableOnNow(giver) ? null : here.Reason.NullOrEmpty() ? (string)"RUT_Bench_NotHere".Translate() : here.Reason.CapitalizeFirst();
			}
			var studies = new List<ResearchProjectDef>();
			if (r.researchPrerequisite != null) studies.Add(r.researchPrerequisite);
			if (r.researchPrerequisites != null) studies.AddRange(r.researchPrerequisites);
			studies.RemoveAll(s => s.IsFinished);
			if (studies.Any(s => s.IsHidden))
			{
				return null;
			}
			if (studies.Count > 0)
			{
				return "RUT_Bench_NeedsResearch".Translate(studies.Distinct().Select(s => s.LabelCap.Resolve()).ToCommaList());
			}
			if (r.memePrerequisitesAny != null && !r.memePrerequisitesAny.Any(m => Faction.OfPlayer.ideos.HasAnyIdeoWithMeme(m)))
			{
				return "RUT_Bench_NeedsBelief".Translate(r.memePrerequisitesAny.Select(m => m.LabelCap.Resolve()).ToCommaListOr());
			}
			return (r.fromIdeoBuildingPreceptOnly ? "RUT_Bench_NeedsFaith" : "RUT_Bench_NotYourPeople").Translate();
		}

		/// <summary>What it takes, or what is missing now. Asked only for a row that is on the screen.</summary>
		private void Ask(Line l)
		{
			l.asked = true;
			if (l.recipe == null || l.option.Disabled)
			{
				return;
			}
			Map map = giver?.MapHeld;
			if (map != null)
			{
				if (!map.mapPawns.FreeColonists.Any(p => l.recipe.PawnSatisfiesSkillRequirements(p)) && !l.recipe.skillRequirements.NullOrEmpty())
				{
					l.lacks = true;
					l.words = "RUT_Bench_NobodyCan".Translate(l.recipe.skillRequirements.Select(s => s.skill.LabelCap.Resolve() + " " + s.minLevel).ToCommaList());
					return;
				}
				List<ThingDef> missing = l.recipe.PotentiallyMissingIngredients(null, map).ToList();
				if (missing.Count > 0)
				{
					l.lacks = true;
					l.words = "RUT_Bench_Missing".Translate(missing.Select(d => d.label).Distinct().ToCommaList());
					return;
				}
			}
			l.words = "RUT_Bench_Takes".Translate(Takes(l.recipe));
		}

		internal static string Takes(RecipeDef r) => r.ingredients.NullOrEmpty() ? "RUT_Bench_TakesNothing".Translate().RawText
			: r.ingredients.Where(i => !i.filter.Summary.NullOrEmpty()).Select(i => r.IngredientValueGetter.BillRequirementsDescription(r, i)).ToCommaList();

		public override void DoWindowContents(Rect inRect)
		{
			Text.Font = GameFont.Small;
			BenchLook.Words(new Rect(0f, 0f, inRect.width - 44f, 30f), "RUT_Bench_AddTitle".Translate((giver?.LabelShortCap ?? "").StripTags()), BenchLook.C("heading"), true, GameFont.Medium);
			if (BenchLook.SignKey(BenchSpots.Mark("picker.close", new Rect(inRect.width - 32f, 0f, 32f, 32f)), "signCross", null))
			{
				Close();
			}
			var field = new Rect(0f, 40f, inRect.width, 30f);
			GUI.SetNextControlName("RUT_BenchSearch");
			search = Widgets.TextField(BenchSpots.Mark("picker.search", field), search);
			if (first && Event.current.type == EventType.Repaint)
			{
				first = false;
				UI.FocusControl("RUT_BenchSearch", this);
			}
			if (search.NullOrEmpty())
			{
				BenchLook.Words(new Rect(34f, 40f, 300f, 30f), "RUT_Bench_Search".Translate(), BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.MiddleLeft);
			}
			if (BenchLook.Paints)
			{
				GUI.DrawTexture(new Rect(field.xMax - 26f, field.y + 6f, 18f, 18f), BenchLook.Tex("signSearch"));
			}
			if (searched != search)
			{
				searched = search;
				shownNow = now.Where(Fits).ToList();
				shownLater = later.Where(Fits).ToList();
				scroll = Vector2.zero;
			}
			var list = new Rect(0f, 80f, inRect.width, inRect.height - 80f);
			Widgets.DrawMenuSection(list);
			list = list.ContractedBy(3f);
			float high = shownNow.Count * RowHigh + (shownLater.Count > 0 ? HeadHigh + shownLater.Count * RowHigh : 0f);
			if (shownNow.Count + shownLater.Count == 0)
			{
				BenchLook.Words(list, (now.Count + later.Count == 0 ? "RUT_Bench_MakesNothing" : "RUT_Bench_NothingFound").Translate(), BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.MiddleCenter);
			}
			var view = new Rect(0f, 0f, list.width - 16f, Mathf.Max(high, list.height - 1f));
			Widgets.BeginScrollView(list, ref scroll, view);
			float y = 0f;
			for (int i = 0; i < shownNow.Count; i++, y += RowHigh)
			{
				Row(shownNow[i], new Rect(0f, y, view.width, RowHigh), i, list, true);
			}
			if (shownLater.Count > 0)
			{
				BenchLook.Heading(new Rect(10f, y + 7f, view.width, 22f), "RUT_Bench_Later".Translate(), BenchLook.C("quiet"));
				y += HeadHigh;
				for (int i = 0; i < shownLater.Count; i++, y += RowHigh)
				{
					Row(shownLater[i], new Rect(0f, y, view.width, RowHigh), i, list, false);
				}
			}
			Widgets.EndScrollView();
		}

		private bool Fits(Line l)
		{
			if (search.NullOrEmpty())
			{
				return true;
			}
			foreach (string word in search.Split(' '))
			{
				if (l.label.IndexOf(word, StringComparison.CurrentCultureIgnoreCase) < 0 && (l.words == null || l.words.IndexOf(word, StringComparison.CurrentCultureIgnoreCase) < 0))
				{
					return false;
				}
			}
			return true;
		}

		private void Row(Line l, Rect r, int index, Rect list, bool can)
		{
			if (r.yMax < scroll.y || r.y > scroll.y + list.height)
			{
				return;
			}
			if (!l.asked)
			{
				Ask(l);
			}
			can = can && !l.option.Disabled;
			BenchSpots.Mark((can ? "pick." : "later.") + index, r);
			bool over = Mouse.IsOver(r);
			if (BenchLook.Paints)
			{
				if (can && over) Widgets.DrawBoxSolid(r, BenchLook.C("plateChosen"));
				Widgets.DrawLineHorizontal(0f, r.yMax - 1f, r.width, BenchLook.C("lineDim"));
				var icon = new Rect(8f, r.y + 6f, 38f, 38f);
				if (!can) GUI.color = BenchLook.C("off");
				Texture2D own = l.option == null ? null : iconOf(l.option);
				ThingDef item = l.option == null ? null : itemOf(l.option);
				if (own != null) GUI.DrawTexture(icon, own, ScaleMode.ScaleToFit);
				else if (item != null) Widgets.ThingIcon(icon, item, null, l.option.thingStyle);
				else if (l.recipe != null) BenchLook.Picture(icon, l.recipe);
				GUI.color = Color.white;
				float room = r.width - 58f - 38f;
				if (l.words.NullOrEmpty())
				{
					BenchLook.Words(new Rect(58f, r.y, room, r.height), l.label, can ? BenchLook.C("ink") : BenchLook.C("quiet"), can, GameFont.Small, TextAnchor.MiddleLeft);
				}
				else
				{
					BenchLook.Words(new Rect(58f, r.y + 4f, room, 22f), l.label, can ? BenchLook.C("ink") : BenchLook.C("quiet"), can);
					BenchLook.Words(new Rect(58f, r.y + 25f, room, 22f), l.words, l.lacks ? BenchLook.C("bad") : BenchLook.C("quiet"));
				}
			}
			if (l.option?.extraPartOnGUI != null)
			{
				if (l.option.extraPartOnGUI(new Rect(r.xMax - 36f, r.y + (r.height - 30f) / 2f, l.option.extraPartWidth, 30f)))
				{
					return;
				}
			}
			else if (l.recipe != null)
			{
				Widgets.InfoCardButton(r.xMax - 31f, r.y + (r.height - 24f) / 2f, l.recipe);
			}
			if (over && !l.words.NullOrEmpty() && !can)
			{
				BenchLook.Tip(r, l.label + "\n\n" + l.words);
			}
			if (!can)
			{
				return;
			}
			if (over && BenchLook.Paints)
			{
				float at = 18f + 83f + r.y - scroll.y;
				l.option.mouseoverGuiAction?.Invoke(new Rect(0f, at, windowRect.width + BenchRules.Housing, r.height));
			}
			if (Widgets.ButtonInvisible(r))
			{
				int before = stack.Count;
				Close(false);
				l.option.Chosen(false, null);
				if (stack.Count > before)
				{
					added?.Invoke(stack[stack.Count - 1]);
				}
			}
		}
	}
}
