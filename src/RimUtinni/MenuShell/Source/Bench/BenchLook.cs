// BenchLook: the few things that the bench window draws by itself. Every colour and picture is a name of the one skin file.
using System.Collections.Generic;
using System.Linq;
using RimMandrake.Shared;
using LudeonTK;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimUtinni.MenuShell
{
	[StaticConstructorOnStartup]
	internal static class BenchLook
	{
		private static readonly Dictionary<int, GUIStyle> styles = new Dictionary<int, GUIStyle>();
		private static readonly Dictionary<(string, int, int), string> fitted = new Dictionary<(string, int, int), string>();
		private static readonly Dictionary<RecipeDef, ThingDef> pictures = new Dictionary<RecipeDef, ThingDef>();
		private static readonly Dictionary<char, float> wide = new Dictionary<char, float>();

		internal static Color C(string name) => SkinHome.Colour(name, Color.white);

		internal static Texture2D Tex(string name) => SkinLight.Texture(name) ?? BaseContent.ClearTex;

		internal static bool Paints => Event.current.type == EventType.Repaint;

		// ------------------------------------------------------------------------------------------------ words
		private static int Id(GameFont font, bool bold, TextAnchor anchor, bool wrap) => (int)font + (bold ? 4 : 0) + (wrap ? 8 : 0) + 16 * (int)anchor;

		private static GUIStyle Style(GameFont font, bool bold, TextAnchor anchor = TextAnchor.UpperLeft, bool wrap = false)
		{
			int id = Id(font, bold, anchor, wrap);
			if (!styles.TryGetValue(id, out GUIStyle s))
			{
				s = new GUIStyle(Text.fontStyles[(int)font]) { alignment = anchor, wordWrap = wrap };
				s.normal.textColor = Color.white;
				if (bold)
				{
					s.fontStyle = FontStyle.Bold;
					if (font == GameFont.Small && s.fontSize > 0)
					{
						s.fontSize += 1;  // a name leads its row
					}
				}
				styles[id] = s;
			}
			return s;
		}

		internal static void Words(Rect r, string text, Color colour, bool bold = false, GameFont font = GameFont.Small, TextAnchor anchor = TextAnchor.UpperLeft, bool wrap = false)
		{
			if (!Paints || text.NullOrEmpty())
			{
				return;
			}
			Color kept = GUI.contentColor;
			GUI.contentColor = colour;
			GUI.Label(UIScaling.AdjustRectToUIScaling(r), wrap ? text : Fit(text, r.width, font, bold), Style(font, bold, anchor, wrap));
			GUI.contentColor = kept;
		}

		private static readonly Dictionary<(string, int, int), float> sizes = new Dictionary<(string, int, int), float>();
		private static float sizesAt;

		/// <summary>To measure words costs more than to draw them, so each measure is kept until the interface scale changes.</summary>
		private static float Size(string text, int width, GameFont font, bool bold)
		{
			if (sizesAt != Prefs.UIScale || sizes.Count > 4000)
			{
				sizesAt = Prefs.UIScale;
				sizes.Clear();
				fitted.Clear();
				wide.Clear();
			}
			var key = (text, width, Id(font, bold, 0, width > 0));
			if (!sizes.TryGetValue(key, out float v))
			{
				var words = new GUIContent(text);
				sizes[key] = v = width > 0 ? Style(font, bold, TextAnchor.UpperLeft, true).CalcHeight(words, width) : Style(font, bold).CalcSize(words).x;
			}
			return v;
		}

		internal static float Wide(string text, GameFont font = GameFont.Small, bool bold = false) => text.NullOrEmpty() ? 0f : Size(text, 0, font, bold);

		internal static float High(string text, float width, GameFont font = GameFont.Small) => Size(text, Mathf.Max(1, (int)width), font, false);

		/// <summary>The words, or as many of them as there is room for, and three dots.</summary>
		internal static string Fit(string text, float width, GameFont font = GameFont.Small, bool bold = false)
		{
			var key = (text, (int)width, Id(font, bold, 0, false));
			if (fitted.TryGetValue(key, out string s))
			{
				return s;
			}
			s = text;
			if (Wide(text, font, bold) > width)
			{
				int lo = 0, hi = text.Length;
				while (lo < hi)
				{
					int mid = (lo + hi + 1) / 2;
					if (Wide(text.Substring(0, mid).TrimEnd() + "...", font, bold) <= width) lo = mid;
					else hi = mid - 1;
				}
				s = text.Substring(0, lo).TrimEnd() + "...";
			}
			if (fitted.Count > 4000)
			{
				fitted.Clear();
			}
			return fitted[key] = s;
		}

		/// <summary>The heading of a pane: capitals with air between them.</summary>
		internal static void Heading(Rect r, string text, Color colour)
		{
			if (!Paints)
			{
				return;
			}
			const float air = 1.8f;
			float x = r.x;
			foreach (char c in text.ToUpper())
			{
				if (!wide.TryGetValue(c, out float w))
				{
					wide[c] = w = c == ' ' ? 4f : Wide(c.ToString(), GameFont.Small, true);
				}
				if (x + w > r.xMax - 12f)
				{
					Words(new Rect(x, r.y, 16f, r.height), "...", colour, true);
					return;
				}
				Words(new Rect(x, r.y, w + 2f, r.height), c.ToString(), colour, true);
				x += w + air;
			}
		}

		// ------------------------------------------------------------------------------------------------ keys
		/// <summary>A key with words: the game's own button, which the skin dresses. `lit`: the one key that carries the window's act.</summary>
		internal static bool Key(Rect r, string label, string tip = null, bool lit = false, bool on = true, string sign = null)
		{
			Text.Font = GameFont.Small;
			GUI.color = on ? Color.white : C("off");
			Patch_Widgets_ButtonTextWorker.Lit = lit && on;
			bool hit = Widgets.ButtonText(r, "", true, true, on);
			Patch_Widgets_ButtonTextWorker.Lit = false;
			GUI.color = Color.white;
			Color ink = !on ? C("quiet") : lit && SkinReach.Active && !Mouse.IsOver(r) ? C("inkOnLit") : C("key");
			float words = Mathf.Min(Wide(label, GameFont.Small, lit), r.width - (sign == null ? 8f : 30f)), x = r.x + (r.width - words - (sign == null ? 0f : 18f)) / 2f;
			Words(new Rect(x, r.y, words + 1f, r.height), label, ink, lit, GameFont.Small, TextAnchor.MiddleLeft);
			if (sign != null)
			{
				Sign(new Rect(x + words + 4f, r.y + (r.height - 14f) / 2f, 14f, 14f), sign, ink);
			}
			Tip(r, tip);
			return hit && on;
		}

		/// <summary>A tab over a pane: the game's own, which the skin lights when it is open. True when he presses it.</summary>
		internal static bool Tab(Rect r, string label, bool open)
		{
			bool over = Mouse.IsOver(r);
			if (Paints)
			{
				Text.Font = GameFont.Small;
				new TabRecord("", null, open).Draw(r);
				Words(r, label, open && SkinReach.Active && !over ? C("inkOnLit") : over ? C("linkOver") : C("key"), open, GameFont.Small, TextAnchor.MiddleCenter);
			}
			return Widgets.ButtonInvisible(r);
		}

		/// <summary>A small key with a sign on it.</summary>
		internal static bool SignKey(Rect r, string sign, string tip, bool bad = false, bool on = true, float size = 16f)
		{
			bool over = on && Mouse.IsOver(r);
			if (Paints)
			{
				GUI.color = on ? Color.white : C("off");
				Widgets.DrawAtlas(r, over && !bad ? Tex("buttonOver") : bad ? Tex("buttonBad") : Tex("button"));
				GUI.color = Color.white;
				Sign(r.ContractedBy((r.width - size) / 2f, (r.height - size) / 2f), sign, !on ? C("off") : over ? C("linkOver") : bad ? C("bad") : Color.white);
			}
			Tip(r, tip);
			return Widgets.ButtonInvisible(r, on) && on;
		}

		private static void Sign(Rect r, string sign, Color tint)
		{
			if (Paints)
			{
				GUI.color = tint;
				GUI.DrawTexture(r, SkinLight.Texture(sign) ?? BaseContent.ClearTex);
				GUI.color = Color.white;
			}
		}

		internal static void Tip(Rect r, string tip)
		{
			if (!tip.NullOrEmpty() && Mouse.IsOver(r))
			{
				TooltipHandler.TipRegion(r, tip);
			}
		}

		/// <summary>A lamp or an empty one with words beside it: one of a few. True when he presses it.</summary>
		internal static bool Radio(Rect r, string label, bool chosen, string tip = null, string sign = null)
		{
			if (Paints)
			{
				if (Mouse.IsOver(r)) Widgets.DrawHighlight(r);
				GUI.DrawTexture(new Rect(r.x - 2f, r.y + (r.height - 24f) / 2f, 24f, 24f), chosen ? Tex("radioOn") : Tex("radioOff"));
				float room = r.width - 27f - (sign == null ? 0f : 18f);
				Words(new Rect(r.x + 27f, r.y, room, r.height), label, chosen ? C("ink") : C("quiet"), false, GameFont.Small, TextAnchor.MiddleLeft);
				if (sign != null)
				{
					Sign(new Rect(r.x + 31f + Mathf.Min(room - 4f, Wide(label)), r.y + (r.height - 14f) / 2f, 14f, 14f), sign, Color.white);
				}
			}
			Tip(r, tip);
			if (!Widgets.ButtonInvisible(r))
			{
				return false;
			}
			SoundDefOf.Tick_High.PlayOneShotOnCamera();
			return true;
		}

		/// <summary>A box with words beside it. True when he changed it.</summary>
		internal static bool Check(Rect r, string label, ref bool on, string tip = null, ThingDef picture = null)
		{
			float x = r.x + 27f;
			if (Paints)
			{
				if (Mouse.IsOver(r)) Widgets.DrawHighlight(r);
				GUI.DrawTexture(new Rect(r.x - 2f, r.y + (r.height - 24f) / 2f, 24f, 24f), on ? Tex("checkOn") : Tex("checkOff"));
				if (picture != null)
				{
					Widgets.ThingIcon(new Rect(x, r.y + (r.height - 20f) / 2f, 20f, 20f), picture);
					x += 25f;
				}
				Words(new Rect(x, r.y, r.xMax - x, r.height), label, on ? C("ink") : C("quiet"), false, GameFont.Small, TextAnchor.MiddleLeft);
			}
			Tip(r, tip);
			if (!Widgets.ButtonInvisible(r))
			{
				return false;
			}
			on = !on;
			(on ? SoundDefOf.Checkbox_TurnedOn : SoundDefOf.Checkbox_TurnedOff).PlayOneShotOnCamera();
			return true;
		}

		/// <summary>The game's slider, with its rail lit up to the handle.</summary>
		internal static float Slide(Rect r, float value, float min, float max, float roundTo = 1f)
		{
			float got = Widgets.HorizontalSlider(r, value, min, max, true, null, null, null, roundTo);
			if (Paints && SkinReach.Active)
			{
				float at = Mathf.Clamp01((got - min) / (max - min)) * (r.width - 12f);
				Widgets.DrawBoxSolid(new Rect(r.x + 7f, r.center.y - 2f, at, 4f), C("accent"));
				GUI.DrawTexture(new Rect(r.x + at - 5f, r.center.y - 11f, 22f, 22f), Tex("sliderHandle"));
			}
			return got;
		}

		/// <summary>A range of the game with the rail and the handles of its slider: the game draws it, and here it is drawn over.</summary>
		internal static void Span(Rect r, float from, float to)
		{
			if (!Paints || !SkinReach.Active)
			{
				return;
			}
			float x = r.x + 8f, w = r.width - 16f, y = r.yMax - 8f;
			Widgets.DrawBoxSolid(new Rect(r.x - 8f, y - 7f, r.width + 16f, 15f), C("plate").ToOpaque());
			GUI.color = C("quiet");
			Widgets.DrawAtlas(new Rect(x, y - 4f, w, 8f), Tex("sliderRail"));
			GUI.color = Color.white;
			from = x + w * Mathf.Clamp01(from);
			to = x + w * Mathf.Clamp01(to);
			Widgets.DrawBoxSolid(new Rect(from, y - 2f, to - from, 4f), C("accent"));
			foreach (float at in new[] { from, to })
			{
				GUI.DrawTexture(new Rect(at - 9f, y - 9f, 18f, 18f), Tex("sliderHandle"));
			}
		}

		private static readonly RectOffset padded = new RectOffset(10, 8, 0, 0);

		/// <summary>The game's text field, its words clear of the left line.</summary>
		internal static string Field(Rect r, string text)
		{
			GUIStyle s = Text.CurTextFieldStyle;
			RectOffset was = s.padding;
			s.padding = new RectOffset(padded.left, padded.right, was.top, was.bottom);
			try
			{
				return Widgets.TextField(r, text);
			}
			finally
			{
				s.padding = was;
			}
		}

		// ------------------------------------------------------------------------------------------------ signs of state
		internal static void Lamp(float x, float y, BenchLight light)
		{
			if (Paints)
			{
				GUI.DrawTexture(new Rect(x - 12f, y - 12f, 24f, 24f), light == BenchLight.Working ? Tex("lampLit") : light == BenchLight.Paused ? Tex("lampBad") : light == BenchLight.Off ? Tex("lampOff") : Tex("lamp"));
			}
		}

		internal static Color InkOf(BenchLight light) => light == BenchLight.Working ? C("accent") : light == BenchLight.Paused ? C("bad") : light == BenchLight.Off ? C("quiet") : C("ink");

		/// <summary>A thin bar, lighter in its upper half.</summary>
		internal static void Bar(Rect r, float full)
		{
			if (!Paints)
			{
				return;
			}
			Widgets.DrawBoxSolid(r, C("line"));
			Widgets.DrawBoxSolid(r.ContractedBy(1f), Color.Lerp(C("barBack"), C("line"), 0.22f));
			if (full > 0.005f)
			{
				float w = Mathf.Max(2f, Mathf.Round(r.width * full));
				Widgets.DrawBoxSolid(new Rect(r.x, r.y, w, r.height), C("litBottom"));
				Widgets.DrawBoxSolid(new Rect(r.x, r.y, w, Mathf.Floor(r.height / 2f)), C("litTop"));
			}
		}

		internal static void Frame(Rect r, Color line)
		{
			if (Paints)
			{
				GUI.color = line;
				Widgets.DrawBox(r);
				GUI.color = Color.white;
			}
		}

		// ------------------------------------------------------------------------------------------------ the picture of a bill
		/// <summary>The thing that a recipe makes; where it makes none or many, a thing that it works on.</summary>
		internal static ThingDef PictureOf(RecipeDef recipe)
		{
			if (pictures.TryGetValue(recipe, out ThingDef d))
			{
				return d;
			}
			bool Good(ThingDef t) => t != null && t.uiIcon != null && t.uiIcon != BaseContent.BadTex;
			d = recipe.UIIconThing;
			if (!Good(d)) d = recipe.products?.Select(p => p.thingDef).FirstOrDefault(Good);
			if (!Good(d)) d = recipe.addsHediff?.spawnThingOnRemoved;
			if (!Good(d) && recipe.ingredients != null)
			{
				// the thing that only this recipe takes says more than the medicine beside it
				d = recipe.ingredients.Where(i => i.IsFixedIngredient).Select(i => i.FixedIngredient).Concat(recipe.ingredients.Select(i => i.filter.AllowedThingDefs.FirstOrDefault(Good)))
					.Where(Good).OrderBy(t => t.IsMedicine ? 1 : 0).FirstOrDefault();
			}
			if (!Good(d) && recipe.fixedIngredientFilter != null) d = recipe.fixedIngredientFilter.AllowedThingDefs.FirstOrDefault(Good);
			if (!Good(d) && recipe.IsSurgery) d = ThingDefOf.MedicineIndustrial;
			return pictures[recipe] = Good(d) ? d : null;
		}

		internal static void Picture(Rect r, RecipeDef recipe, ThingStyleDef style = null, int? index = null)
		{
			if (!Paints)
			{
				return;
			}
			if (recipe.UIIcon != null)
			{
				GUI.DrawTexture(r, recipe.UIIcon, ScaleMode.ScaleToFit);
				return;
			}
			ThingDef d = PictureOf(recipe);
			if (d != null)
			{
				Widgets.ThingIcon(r, d, null, style, 1f, null, index);
			}
			else
			{
				Sign(r.ContractedBy(r.width / 4f), "signInfo", Color.white);
			}
			GUI.color = Color.white;
		}
	}
}
