// SkinReach: how the one home of the skin (Textures/Skin/skin.xml, read by _Shared/Skin/SkinHome.cs) reaches the game's own
// windows, and with them every window of every mod that draws with the game's own widgets.
// Page: design/specs/2026-12-31-jawa-interface/one_skin.md.
//
// Two acts, both switched by one Mod Setting and both undone at once when it goes off:
//   1. Every line of the home's <game> list names a static field of the game (a Color or a Texture2D). The reach
//      keeps the game's own value, then sets the skin's. This is the method of the deleted RustChrome mod, made to
//      read its fields and values from the home; the game reads these fields at each draw, so nothing is patched.
//   2. One Harmony prefix on DefaultWindowDrawing.DoWindowBackground, the one call through which every Window of
//      the game and of every mod draws its ground (Verse/Window.cs: windowDrawing.DoWindowBackground). It draws
//      the skin's tiled face and its 9-slice frame in place of the game's flat colour and one-pixel box.
// What this cannot reach is stated on the page: a window that draws its own pictures or its own colours.
using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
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
			public string name;
			public FieldInfo field;
			public object own;   // the game's own value, kept before the first set
			public object skin;  // the value of the home
		}

		private static readonly List<Held> held = new List<Held>();
		private static readonly List<string> skipped = new List<string>();
		private static bool built;

		private static Texture2D frame;
		private static Texture2D face;
		private static Color faceTint = Color.white;
		private static float faceInset;
		private static float frameMinSide;

		/// <summary>True while the skin is on the game's fields and the window prefix draws.</summary>
		public static bool Active { get; private set; }

		/// <summary>Windows whose ground the reach drew since the game started (repaint events).</summary>
		public static long WindowsDrawn { get; private set; }

		static SkinReach()
		{
			Apply(MenuShellMod.settings == null || MenuShellMod.settings.skinEnabled);
		}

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
			foreach (SkinFieldSet set in SkinHome.Game)
			{
				int dot = set.field.LastIndexOf('.');
				Type type = dot > 0 ? GenTypes.GetTypeInAnyAssembly(set.field.Substring(0, dot)) : null;
				FieldInfo field = type == null ? null
					: type.GetField(set.field.Substring(dot + 1), BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic);
				object value = null;
				string why = null;
				if (field == null)
				{
					why = "the game has no such field";
				}
				else if (set.colour != null)
				{
					Color c;
					SkinHome.TryColour(set.colour, out c);
					value = c;
					if (field.FieldType != typeof(Color)) why = "the field is not a Color";
				}
				else
				{
					if (field.FieldType != typeof(Texture2D))
					{
						why = "the field is not a Texture2D";
					}
					else if (set.solid != null)
					{
						Color c;
						SkinHome.TryColour(set.solid, out c);
						value = SolidColorMaterials.NewSolidColorTexture(new Color(c.r, c.g, c.b, 1f));
					}
					else
					{
						value = SkinHome.Texture(set.texture);
						if (value == null) why = "no running mod carries the picture " + SkinHome.TexturePath(set.texture);
					}
				}
				if (why != null)
				{
					skipped.Add(set.field + " (" + why + ")");
					continue;
				}
				held.Add(new Held { name = set.field, field = field, own = field.GetValue(null), skin = value });
			}
			frame = SkinHome.Texture("windowFrame");
			face = SkinHome.Texture("windowFace");
			if (face != null)
			{
				face.wrapMode = TextureWrapMode.Repeat;
			}
			Color ground;
			if (SkinHome.TryColour("face", out ground))
			{
				faceTint = face != null ? new Color(1f, 1f, 1f, ground.a) : ground;
			}
			faceInset = SkinHome.Number("windowFaceInset", 0f);
			frameMinSide = SkinHome.Number("windowFrameMinSide", 96f);
		}

		/// <summary>Puts the skin on the game's fields (true) or the game's own values back (false). Safe to call again,
		/// for example from the Mod Settings switch.</summary>
		public static void Apply(bool on)
		{
			Build();
			foreach (Held h in held)
			{
				h.field.SetValue(null, on ? h.skin : h.own);
			}
			Active = on && SkinHome.Present;
			if (SkinHome.Source == null)
			{
				Log.Warning(Tag + "no running mod carries " + SkinHome.RelPath + ": the game keeps its own look.");
			}
			else if (SkinHome.Problem == null)
			{
				string line = Tag + "skin '" + SkinHome.Name + "' " + (Active ? "on" : "off") + ": " + held.Count + " game fields "
					+ (Active ? "set" : "given back") + ", window frame " + (frame != null ? "drawn" : "not named") + ".";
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

		/// <summary>True when the reach drew the ground of a window, so the game's own draw is skipped.</summary>
		internal static bool DrawWindow(Rect rect)
		{
			if (!Active || frame == null || rect.width < frameMinSide || rect.height < frameMinSide)
			{
				return false;
			}
			if (Event.current.type != EventType.Repaint)
			{
				return true;
			}
			Rect inner = rect.ContractedBy(faceInset);
			GUI.color = faceTint;
			if (face != null)
			{
				GUI.DrawTextureWithTexCoords(inner, face, new Rect(0f, 0f, inner.width / face.width, inner.height / face.height));
			}
			else
			{
				GUI.DrawTexture(inner, BaseContent.WhiteTex);
			}
			GUI.color = Color.white;
			Widgets.DrawAtlas(rect, frame);
			WindowsDrawn++;
			return true;
		}

		/// <summary>Live proof (jawa/static_call): what the home gave, what each game field holds now, and whether the
		/// window prefix draws. With "toggle" it also switches the skin off and on through the shipped Apply and reads
		/// the fields after each, then puts the player's setting back.</summary>
		public static string Proof(string args)
		{
			bool was = MenuShellMod.settings == null || MenuShellMod.settings.skinEnabled;
			try
			{
				string s = "source=" + (SkinHome.Source ?? "NONE") + " problem=" + (SkinHome.Problem ?? "none") + " name=" + (SkinHome.Name ?? "-")
					+ " active=" + Active + " fields=" + held.Count + " skipped=" + skipped.Count
					+ " frame=" + (frame == null ? "-" : frame.width + "x" + frame.height)
					+ " face=" + (face == null ? "-" : face.width + "x" + face.height)
					+ " patched=" + PatchApplier.Patched + " patch_failures=" + PatchApplier.Failures.Count
					+ " windows_drawn=" + WindowsDrawn + " now_skin=" + CountHolding(true) + " now_own=" + CountHolding(false);
				if (args != null && args.Contains("toggle"))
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
				if (args != null && args.Contains("toggle"))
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
				if (Equals(h.field.GetValue(null), skin ? h.skin : h.own))
				{
					n++;
				}
			}
			return n;
		}
	}

	[HarmonyPatch(typeof(DefaultWindowDrawing), nameof(DefaultWindowDrawing.DoWindowBackground))]
	internal static class Patch_DefaultWindowDrawing_DoWindowBackground
	{
		private static bool Prefix(Rect rect)
		{
			return !SkinReach.DrawWindow(rect);
		}
	}
}
