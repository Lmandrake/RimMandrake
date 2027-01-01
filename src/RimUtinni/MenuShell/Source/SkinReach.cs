// SkinReach: how the one home of the skin (Textures/Skin/skin.xml, read by _Shared/Skin/SkinHome.cs) reaches the game's own
// windows, and with them every window of every mod that draws with the game's own widgets.
// Page: design/specs/2026-12-31-jawa-interface/one_skin.md.
//
// Three acts, all switched by one Mod Setting and all undone at once when it goes off:
//   1. Every line of the home's <game> list names a static field of the game (a Color, a Texture2D, or one place of a
//      Texture2D array). The reach keeps the game's own value, then sets the skin's. The game reads these fields at each
//      draw, so nothing is patched.
//   2. The text styles and the scrollbars of the game's GUI skin take the home's ink and pictures (SkinStyles.cs).
//   3. A few Harmony patches draw what no field holds (SkinPatches.cs): the glass and line of each window, the sunk pane,
//      the lit key of an open tab, the words of a key. The housing stands outside the window (SkinHousing.cs).
//      A window whose own margin is under the frame's depth (the inspect pane, the architect tab, a pawn table) lays its
//      content out to its edge, so it gets the thin line at the edge, never the line and its light over its content.
// What this cannot reach is stated on the page: a window that draws its own pictures or its own colours.
using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using LudeonTK;
using RimMandrake.Shared;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	[StaticConstructorOnStartup]
	public static class SkinReach
	{
		private const string Tag = "[RimUtinni.MenuShell] ";

		private sealed class Held
		{
			public FieldInfo field;
			public int index = -1;  // a place of an array; -1: the field itself
			public object own;      // the game's own value, kept before the first set
			public object skin;     // the value of the home

			public object Value
			{
				get
				{
					object v = field.GetValue(null);
					return index < 0 ? v : ((Array)v).GetValue(index);
				}
				set
				{
					if (index < 0) field.SetValue(null, value);
					else ((Array)field.GetValue(null)).SetValue(value, index);
				}
			}
		}

		private static readonly List<Held> held = new List<Held>();
		private static readonly List<string> skipped = new List<string>();
		private static bool built;

		private static Texture2D corners, edgeH, edgeV, thin, face, shade, ruler;
		private static Color faceTint = Color.white;
		private static float corner, depth, faceInset, frameMinSide, frameMinMargin, rulerMinSide, rulerDown, wideSide;
		private static AccessTools.FieldRef<Window, IWindowDrawing> drawingOf;  // the developer's windows draw their own ground
		private static Func<Window, float> marginOf;  // Window.Margin is protected; null when the game renamed it

		/// <summary>True while the skin is on the game's fields and the patches draw.</summary>
		public static bool Active { get; private set; }

		/// <summary>Windows whose ground the reach drew since the game started (repaint events), and of those the windows
		/// that got the frame and the windows with a tight margin that got the thin one.</summary>
		public static long WindowsDrawn { get; private set; }
		public static long WindowsFramed { get; private set; }
		public static long WindowsLined { get; private set; }

		/// <summary>The largest picture coordinate that the glass asked for. A coordinate over 1 draws the edge pixels of
		/// the picture as streaks, though the picture is set to repeat (measured live, 2026-12-31).</summary>
		public static float FaceCoordMax { get; private set; }

		static SkinReach()
		{
			Apply(MenuShellMod.settings == null || MenuShellMod.settings.skinEnabled);
		}

		private static float WantedGlow
		{
			get
			{
				float own = MenuShellMod.settings == null ? -1f : MenuShellMod.settings.glow;
				return own >= 0f ? own : ShippedGlow;
			}
		}

		/// <summary>The strength of the light that the home ships, 0 to 1.</summary>
		public static float ShippedGlow => Mathf.Clamp01(SkinHome.Number("glow", 0.6f));

		private static void Build()
		{
			if (built)
			{
				return;
			}
			built = true;
			if (!SkinHome.Present)
			{
				return;
			}
			SkinLight.SetGlow(WantedGlow);
			foreach (SkinFieldSet set in SkinHome.Game)
			{
				string why = Hold(set);
				if (why != null)
				{
					skipped.Add(set.field + " (" + why + ")");
				}
			}
			corners = SkinLight.Texture("windowCorners");
			edgeH = SkinLight.Texture("windowEdgeH");
			edgeV = SkinLight.Texture("windowEdgeV");
			thin = SkinLight.Texture("windowThin");
			face = SkinLight.Texture("windowFace");
			shade = SkinLight.Texture("windowShade");
			ruler = SkinLight.Texture("ruler");
			SkinHousing.Build();
			faceTint = SkinHome.Colour("face", Color.black);
			corner = SkinHome.Number("windowFrameCorner", 32f);
			depth = SkinHome.Number("windowFrameDepth", 18f);
			faceInset = SkinHome.Number("windowFaceInset", 0f);
			frameMinSide = SkinHome.Number("windowFrameMinSide", 96f);
			frameMinMargin = SkinHome.Number("windowFrameMinMargin", 18f);
			rulerDown = SkinHome.Number("rulerDown", 3f);
			wideSide = SkinHome.Number("wideSide", 800f);
			rulerMinSide = SkinHome.Number("rulerMinSide", 420f);
			if (AccessTools.Field(typeof(Window), "windowDrawing") != null)
			{
				drawingOf = AccessTools.FieldRefAccess<Window, IWindowDrawing>("windowDrawing");
			}
			MethodInfo margin = AccessTools.PropertyGetter(typeof(Window), "Margin");
			if (margin == null)
			{
				skipped.Add("Verse.Window.Margin (the game has no such property: every window gets the thick frame)");
			}
			else
			{
				marginOf = AccessTools.MethodDelegate<Func<Window, float>>(margin);
			}
		}

		/// <summary>Keeps the game's own value of one line of the home and the skin's value for it; why not, or null.</summary>
		private static string Hold(SkinFieldSet set)
		{
			string path = set.field;
			int index = -1;
			int open = path.IndexOf('[');
			if (open > 0)
			{
				if (!path.EndsWith("]") || !int.TryParse(path.Substring(open + 1, path.Length - open - 2), out index))
				{
					return "the place in the array is not a number";
				}
				path = path.Substring(0, open);
			}
			int dot = path.LastIndexOf('.');
			Type type = dot > 0 ? GenTypes.GetTypeInAnyAssembly(path.Substring(0, dot)) : null;
			FieldInfo field = type == null ? null
				: type.GetField(path.Substring(dot + 1), BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic);
			if (field == null)
			{
				return "the game has no such field";
			}
			Type want = set.colour != null ? typeof(Color) : typeof(Texture2D);
			if (field.FieldType != (index < 0 ? want : want.MakeArrayType()))
			{
				return "the field is a " + field.FieldType.Name + ", not a " + want.Name + (index < 0 ? "" : "[]");
			}
			if (index >= 0 && ((Array)field.GetValue(null)).Length <= index)
			{
				return "the array has no such place";
			}
			object value;
			Color c;
			if (set.colour != null)
			{
				SkinHome.TryColour(set.colour, out c);
				value = c;
			}
			else if (set.solid != null)
			{
				SkinHome.TryColour(set.solid, out c);
				value = SolidColorMaterials.NewSolidColorTexture(c);
			}
			else
			{
				value = SkinLight.Texture(set.texture);
				if (value == null)
				{
					return "no running mod carries the picture " + SkinHome.TexturePath(set.texture);
				}
			}
			var h = new Held { field = field, index = index, skin = value };
			h.own = h.Value;
			held.Add(h);
			return null;
		}

		/// <summary>Puts the skin on the game's fields (true) or the game's own values back (false). Safe to call again,
		/// for example from the Mod Settings switch.</summary>
		public static void Apply(bool on)
		{
			Build();
			foreach (Held h in held)
			{
				h.Value = on ? h.skin : h.own;
			}
			Active = on && SkinHome.Present;
			SkinStyles.Ask(Active);
			if (SkinHome.Source == null)
			{
				Log.Warning(Tag + "no running mod carries " + SkinHome.RelPath + ": the game keeps its own look.");
			}
			else if (SkinHome.Problem == null)
			{
				string line = Tag + "skin '" + SkinHome.Name + "' " + (Active ? "on" : "off") + ": " + held.Count + " game fields "
					+ (Active ? "set" : "given back") + ", window frame " + (HasFrame ? "drawn" : "not named") + ", glow " + SkinLight.Glow.ToString("0.00") + ".";
				if (skipped.Count > 0)
				{
					Log.Warning(line + " Skipped " + skipped.Count + ": " + string.Join("; ", skipped.ToArray()) + ".");
				}
				else
				{
					Log.Message(line);
				}
			}
		}

		/// <summary>Mixes the pictures again when the player's glow differs from the one they hold.</summary>
		public static void ApplyGlow()
		{
			if (SkinHome.Present && !Mathf.Approximately(WantedGlow, SkinLight.Glow))
			{
				SkinLight.SetGlow(WantedGlow);
			}
		}

		private static bool HasFrame => corners != null && edgeH != null && edgeV != null;

		/// <summary>True when the reach drew the ground of a window, so the game's own draw is skipped.</summary>
		internal static bool DrawWindow(Rect rect)
		{
			if (!Active || !HasFrame || rect.width < frameMinSide || rect.height < frameMinSide)
			{
				return false;
			}
			if (Event.current.type != EventType.Repaint)
			{
				return true;
			}
			// The window that is drawn now (Window.InnerWindowOnGUI sets it before this call). No window: a caller of
			// another mod; it gets the frame, as a window with the game's usual margin does.
			Window window = Find.WindowStack == null ? null : Find.WindowStack.currentlyDrawnWindow;
			bool framed = window == null || marginOf == null || marginOf(window) >= frameMinMargin;
			rect = UIScaling.AdjustRectToUIScaling(rect);
			DrawGlass(framed ? rect.ContractedBy(faceInset) : rect);
			if (framed)
			{
				DrawFrame(rect);
				if (window == null || window.windowRect.y > 2f)
				{
					DrawRuler(rect);  // not on a line that lies against the screen's upper edge
				}
				WindowsFramed++;
			}
			else
			{
				DrawThin(rect);
				WindowsLined++;
			}
			WindowsDrawn++;
			return true;
		}

		/// <summary>The dark glass, one draw with coordinates inside 0..1: a window larger than the picture shows it larger.</summary>
		private static void DrawGlass(Rect r)
		{
			GUI.color = face != null ? Color.white : faceTint;
			if (face != null)
			{
				float k = Mathf.Max(1f, r.width / face.width, r.height / face.height);
				var part = new Rect(0f, 0f, r.width / (face.width * k), r.height / (face.height * k));
				GUI.DrawTextureWithTexCoords(r, face, part);
				FaceCoordMax = Mathf.Max(FaceCoordMax, part.xMax, part.yMax);
			}
			else
			{
				GUI.DrawTexture(r, BaseContent.WhiteTex);
			}
			GUI.color = Color.white;
			if (shade != null)
			{
				GUI.DrawTexture(r, shade);
			}
		}

		/// <summary>The longest length up to `v` that is a whole number of the screen's pixels at his interface scale. The engine puts
		/// each piece of a frame on whole pixels by itself: pieces of other lengths would let the line jump at a joint.</summary>
		internal static float WholePixels(float v) => Mathf.Floor(v * Prefs.UIScale + 0.001f) / Prefs.UIScale;

		private static void DrawFrame(Rect r)
		{
			float c = WholePixels(Mathf.Min(corner, r.width / 2f, r.height / 2f)), d = WholePixels(depth);
			float part = c / corner * 0.5f, deep = d / depth * 0.5f;
			Widgets.DrawTexturePart(new Rect(r.x, r.y, c, c), new Rect(0f, 0f, part, part), corners);
			Widgets.DrawTexturePart(new Rect(r.xMax - c, r.y, c, c), new Rect(1f - part, 0f, part, part), corners);
			Widgets.DrawTexturePart(new Rect(r.x, r.yMax - c, c, c), new Rect(0f, 1f - part, part, part), corners);
			Widgets.DrawTexturePart(new Rect(r.xMax - c, r.yMax - c, c, c), new Rect(1f - part, 1f - part, part, part), corners);
			float run = edgeH.width / 2f;
			for (float x = r.x + c; x < r.xMax - c - 0.01f; x += run)
			{
				float w = Mathf.Min(run, r.xMax - c - x);
				Widgets.DrawTexturePart(new Rect(x, r.y, w, d), new Rect(0f, 0f, w / run, deep), edgeH);
				Widgets.DrawTexturePart(new Rect(x, r.yMax - d, w, d), new Rect(0f, 1f - deep, w / run, deep), edgeH);
			}
			run = edgeV.height / 2f;
			for (float y = r.y + c; y < r.yMax - c - 0.01f; y += run)
			{
				float h = Mathf.Min(run, r.yMax - c - y);
				Widgets.DrawTexturePart(new Rect(r.x, y, d, h), new Rect(0f, 0f, deep, h / run), edgeV);
				Widgets.DrawTexturePart(new Rect(r.xMax - d, y, d, h), new Rect(1f - deep, 0f, deep, h / run), edgeV);
			}
		}

		/// <summary>The ticks and dashes on the upper line of a wide window.</summary>
		private static void DrawRuler(Rect r)
		{
			if (ruler != null && r.width >= rulerMinSide)
			{
				float w = ruler.width / 2f;
				float left = r.xMax - w - 46f, high = ruler.height / 2f;
				GUI.DrawTexture(new Rect(left, r.y + rulerDown, w, high), ruler);
				if (r.width >= wideSide)
				{
					Ticks(left - 250f, left, r.y + rulerDown, high);
					Ticks(r.x + 46f, r.xMax - 46f, r.yMax - 9f - rulerDown, high);
				}
			}
		}

		/// <summary>The ticks alone, 200 pixels to a piece, laid from the right so that they join the ruler.</summary>
		private static void Ticks(float from, float to, float y, float high)
		{
			const float piece = 200f;
			for (float x = to; x > from + 0.5f; x -= piece)
			{
				float w = Mathf.Min(piece, x - from);
				Widgets.DrawTexturePart(new Rect(x - w, y, w, high), new Rect((piece - w) * 2f / ruler.width, 0f, w * 2f / ruler.width, 1f), ruler);
			}
		}

		private static void DrawThin(Rect r)
		{
			GUI.color = Color.white;
			if (thin != null)
			{
				Widgets.DrawAtlas(r, thin);
				return;
			}
			GUI.color = SkinHome.Colour("line", Color.grey);
			Widgets.DrawBox(r);
			GUI.color = Color.white;
		}

		/// <summary>A small readout that draws a window's ground without being a window (a gizmo with a bar, the text of an
		/// alert, a box of the main menu): the flat glass and the thin frame.</summary>
		internal static bool DrawReadout(Rect rect)
		{
			if (!Active || thin == null)
			{
				return false;
			}
			if (Event.current.type == EventType.Repaint)
			{
				GUI.color = faceTint;
				GUI.DrawTexture(rect, BaseContent.WhiteTex);
				DrawThin(rect);
			}
			GUI.color = Color.white;
			return true;
		}

		/// <summary>A window whose ground the reach draws: it is large enough, and it does not bring a ground of its own.</summary>
		internal static bool TakesSkin(Window w)
		{
			return w.windowRect.width >= frameMinSide && w.windowRect.height >= frameMinSide && (drawingOf == null || drawingOf(w) is DefaultWindowDrawing);
		}

		/// <summary>Live proof (jawa/static_call): what the home gave, what each game field holds now, and whether the
		/// window patch draws. With "toggle" it also switches the skin off and on through the shipped Apply and reads
		/// the fields after each, then puts the player's setting back. "off" and "on" switch the picture for a reading
		/// beside the plain game and leave the player's setting alone; "glow=0.3" mixes the pictures for a picture; "click" does what the
		/// engine does before it gives a click to a window, so "cleared" counts the housings that were in the way.</summary>
		public static string Proof(string args)
		{
			args = args ?? "";
			bool was = MenuShellMod.settings == null || MenuShellMod.settings.skinEnabled;
			bool toggle = args.Contains("toggle");
			try
			{
				if (args == "off" || args == "on")
				{
					Apply(args == "on");
				}
				if (args.StartsWith("glow="))
				{
					SkinLight.SetGlow(Mathf.Clamp01(float.Parse(args.Substring(5), System.Globalization.CultureInfo.InvariantCulture)));
				}
				if (args == "click")
				{
					SkinHousing.GetOutOfTheWay();
				}
				string s = "source=" + (SkinHome.Source ?? "NONE").Replace(' ', '_') + " problem=" + (SkinHome.Problem ?? "none") + " name=" + (SkinHome.Name ?? "-").Replace(' ', '_')
					+ " active=" + Active + " fields=" + held.Count + " skipped=" + skipped.Count
					+ " frame=" + (HasFrame ? corners.width + "x" + corners.height : "-")
					+ " face=" + (face == null ? "-" : face.width + "x" + face.height)
					+ " patched=" + PatchApplier.Patched + " patch_failures=" + PatchApplier.Failures.Count
					+ " windows_drawn=" + WindowsDrawn + " framed=" + WindowsFramed + " lined=" + WindowsLined + " now_skin=" + CountHolding(true) + " now_own=" + CountHolding(false)
					+ " face_coord_max=" + FaceCoordMax.ToString("0.###") + (SkinOnWaylith.Here ? " engine=waylith bars=" + SkinOnWaylith.Bars + " text_fields=" + SkinOnWaylith.Fields : " engine=unity styles=" + SkinStyles.Set + " styles_on=" + SkinStyles.On)
					+ " housings=" + SkinHousing.Drawn + " layered=" + SkinHousing.Layered + " cleared=" + SkinHousing.Cleared
					+ " glow=" + SkinLight.Glow.ToString("0.00") + " mixed=" + SkinLight.Mixed + " unmixed=" + SkinLight.Unmixed;
				if (toggle)
				{
					Apply(false);
					s += " off_own=" + CountHolding(false) + " off_active=" + Active;
					Apply(true);
					s += " on_skin=" + CountHolding(true) + " on_active=" + Active;
				}
				if (skipped.Count > 0)
				{
					s += " skipped_list=[" + string.Join("; ", skipped.ToArray()) + "]";
				}
				return s;
			}
			catch (Exception e)
			{
				return "ERROR " + e.GetType().Name + ": " + e.Message;
			}
			finally
			{
				if (toggle)
				{
					Apply(was);
				}
			}
		}

		private static int CountHolding(bool skin)
		{
			int n = 0;
			foreach (Held h in held)
			{
				if (Equals(h.Value, skin ? h.skin : h.own))
				{
					n++;
				}
			}
			return n;
		}
	}
}
