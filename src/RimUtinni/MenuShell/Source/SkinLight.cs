// SkinLight: the pictures of the skin with the light that the player asked for. The home names two files for a picture
// that shines: the picture with no glow, and the same picture with the glow at full strength. This class mixes the two into
// one texture. It reads the files itself: the game's own loader compresses a picture, and a soft light on dark glass then
// shows blocks.
using System.Collections.Generic;
using System.IO;
using RimMandrake.Shared;
using UnityEngine;

namespace RimUtinni.MenuShell
{
	internal static class SkinLight
	{
		private static readonly Dictionary<string, Texture2D> made = new Dictionary<string, Texture2D>();

		/// <summary>The glow that the pictures hold now, 0 to 1.</summary>
		public static float Glow { get; private set; }

		/// <summary>Pictures that hold a mix of two files, and pictures that the home gives a glow whose file could not be read.</summary>
		public static int Mixed { get; private set; }
		public static int Unmixed { get; private set; }

		/// <summary>The named picture of the home with the light of now; null when no running mod carries it. The same object
		/// stays for the life of the game: SetGlow changes its pixels.</summary>
		public static Texture2D Texture(string name)
		{
			Texture2D tex;
			if (!made.TryGetValue(name, out tex))
			{
				tex = Read(SkinHome.TexturePath(name));
				if (tex == null)
				{
					tex = SkinHome.Texture(name);  // a deploy that holds the picture in another format: the game's loader has it
					if (tex != null && SkinHome.GlowPath(name) != null) Unmixed++;
				}
				else
				{
					tex.name = "RUT_Skin_" + name;
					Mix(name, tex);
				}
				made[name] = tex;
			}
			return tex;
		}

		public static void SetGlow(float glow)
		{
			Glow = Mathf.Clamp01(glow);
			Mixed = 0;
			foreach (KeyValuePair<string, Texture2D> p in made)
			{
				if (p.Value != null && p.Value.isReadable && SkinHome.GlowPath(p.Key) != null)
				{
					Mix(p.Key, p.Value);
				}
			}
		}

		private static void Mix(string name, Texture2D into)
		{
			if (SkinHome.GlowPath(name) == null)
			{
				into.Apply(false, true);
				return;
			}
			Texture2D plain = Read(SkinHome.TexturePath(name)), lit = Read(SkinHome.GlowPath(name));
			if (plain == null || lit == null || plain.width != lit.width || plain.height != lit.height)
			{
				Unmixed++;
			}
			else
			{
				Color32[] a = plain.GetPixels32(), b = lit.GetPixels32();
				for (int i = 0; i < a.Length; i++)
				{
					// colours weighted by their own alpha, so a clear pixel lends no dark rim
					float wa = a[i].a * (1f - Glow), wb = b[i].a * Glow, w = wa + wb;
					if (w > 0f)
					{
						a[i] = new Color32((byte)((a[i].r * wa + b[i].r * wb) / w + 0.5f), (byte)((a[i].g * wa + b[i].g * wb) / w + 0.5f),
							(byte)((a[i].b * wa + b[i].b * wb) / w + 0.5f), (byte)(w + 0.5f));
					}
				}
				into.SetPixels32(a);
				into.Apply(false, false);
				Mixed++;
			}
			if (plain != null) Object.Destroy(plain);
			if (lit != null) Object.Destroy(lit);
		}

		/// <summary>The picture at a content path, read from the mod that carries the home; null when there is no such file.</summary>
		private static Texture2D Read(string contentPath)
		{
			if (contentPath == null || SkinHome.Source == null)
			{
				return null;
			}
			string root = Path.GetDirectoryName(Path.GetDirectoryName(SkinHome.Source));  // .../Textures
			string file = Path.Combine(root, contentPath + ".png");
			if (!File.Exists(file))
			{
				return null;
			}
			var tex = new Texture2D(2, 2, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
			if (!tex.LoadImage(File.ReadAllBytes(file), false))
			{
				Object.Destroy(tex);
				return null;
			}
			return tex;
		}
	}
}
