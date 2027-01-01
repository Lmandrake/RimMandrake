// SkinStyles: on RimWorld 1.6, which runs on Unity (for 1.7 see SkinOnWaylith.cs). The parts of the look that live in
// Unity's GUI styles and not in a field of the game: the ink of the text,
// the field that a player types into, and the scrollbars. Unity lets a program touch GUI.skin only inside OnGUI, so a
// switch asks here and the next frame of the window stack carries it out.
using System;
using System.Collections.Generic;
using RimMandrake.Shared;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	internal static class SkinStyles
	{
		private sealed class Kept
		{
			public GUIStyleState state;
			public Color ownInk, ink;
			public Texture2D ownGround, ground;
		}

		private sealed class KeptBorder
		{
			public GUIStyle style;
			public RectOffset own, skin;
		}

		private static readonly List<Kept> kept = new List<Kept>();
		private static readonly List<KeptBorder> borders = new List<KeptBorder>();
		private static bool built, wanted;

		/// <summary>True while the styles hold the skin.</summary>
		public static bool On { get; private set; }

		/// <summary>Style states that the skin sets; 0 before the first frame.</summary>
		public static int Set => kept.Count;

		public static void Ask(bool on)
		{
			wanted = on;
		}

		/// <summary>Called inside OnGUI, before the windows.</summary>
		public static void CatchUp()
		{
			if (wanted == On || SkinOnWaylith.Here)
			{
				return;
			}
			if (!built)
			{
				built = true;
				Build();
			}
			On = wanted;
			foreach (Kept k in kept)
			{
				k.state.textColor = On ? k.ink : k.ownInk;
				k.state.background = On ? k.ground : k.ownGround;
			}
			foreach (KeptBorder b in borders)
			{
				b.style.border = On ? b.skin : b.own;
			}
		}

		private static void Build()
		{
			Color ink;
			if (SkinHome.TryColour("ink", out ink))
			{
				foreach (GUIStyle s in Text.fontStyles) Keep(s, ink, null, 0);
				foreach (GUIStyle s in Text.textAreaReadOnlyStyles) Keep(s, ink, null, 0);
				Texture2D field = SkinLight.Texture("textField");
				foreach (GUIStyle s in Text.textFieldStyles) Keep(s, ink, field, 8);
				foreach (GUIStyle s in Text.textAreaStyles) Keep(s, ink, field, 8);
			}
			Texture2D track = SkinLight.Texture("scrollTrack"), thumb = SkinLight.Texture("scrollThumb");
			if (track != null && thumb != null)
			{
				Keep(GUI.skin.verticalScrollbar, null, track, 5);
				Keep(GUI.skin.verticalScrollbarThumb, null, thumb, 5);
				Keep(GUI.skin.horizontalScrollbar, null, track, 5);
				Keep(GUI.skin.horizontalScrollbarThumb, null, thumb, 5);
			}
		}

		/// <summary>Keeps every state of a style. A state that the game leaves without a ground stays so, except the resting one.</summary>
		private static void Keep(GUIStyle style, Color? ink, Texture2D ground, int border)
		{
			GUIStyleState[] states = { style.normal, style.hover, style.active, style.focused, style.onNormal, style.onHover, style.onActive, style.onFocused };
			for (int i = 0; i < states.Length; i++)
			{
				GUIStyleState s = states[i];
				Texture2D own = s.background;
				kept.Add(new Kept { state = s, ownInk = s.textColor, ink = ink ?? s.textColor, ownGround = own, ground = ground != null && (own != null || i == 0) ? ground : own });
			}
			if (ground != null)
			{
				RectOffset b = style.border;
				borders.Add(new KeptBorder { style = style, own = new RectOffset(b.left, b.right, b.top, b.bottom), skin = new RectOffset(border, border, border, border) });
			}
		}
	}
}
