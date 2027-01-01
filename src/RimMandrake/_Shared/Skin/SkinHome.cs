// SkinHome: the one reader of the one home of the interface skin (design/specs/2026-12-31-jawa-interface/one_skin.md).
//
// The home is ONE data file, `Textures/Skin/skin.xml`, in the mod that owns the look (today src/RimUtinni/MenuShell).
// It sits under Textures/ because every deploy tool of ours carries that folder (one of them copies only the game's
// own folder names), and the game's texture loader reads only picture files there (ModContentLoader: .png .jpg .jpeg
// .psd .dds). It names every colour and every texture of the interface once. A change there changes
// the game's own windows (the Menu Shell's reach sets the game's static fields from it), and every window of ours
// that asks this class for a colour or a texture by name.
//
// Source-linked into each mod that draws with the skin (<Compile Include="..\..\_Shared\Skin\SkinHome.cs" />), like
// _Shared/SettingsKit: every type here is INTERNAL, so no mod needs a reference to the mod that owns the look, and
// neither mod names a defName of the other. Each assembly reads the small file once, at its first question.
//
// The four answers stay apart: no running mod carries the file (Source == null, Problem == null: draw with the
// game's own look), the file is there and cannot be read (Problem != null, one red line), the file is read and does
// not name the thing asked for (TryColour false, Texture null), and the thing is there.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Xml;
using UnityEngine;
using Verse;

namespace RimMandrake.Shared
{
	/// <summary>One line of the home's &lt;game&gt; list: a static field of the game, and the named colour, the named
	/// texture or the named colour as a one-colour texture that the reach puts into it.</summary>
	internal struct SkinFieldSet
	{
		public string field;    // "Verse.Widgets.WindowBGFillColor"
		public string colour;   // a name of <colours>: the field is a Color
		public string texture;  // a name of <textures>: the field is a Texture2D
		public string solid;    // a name of <colours>: the field is a Texture2D of that one colour
	}

	internal static class SkinHome
	{
		/// <summary>Where the home is, inside a content folder of a mod.</summary>
		public const string RelPath = "Textures/Skin/skin.xml";

		private static bool loaded;
		private static string source;
		private static string problem;
		private static string name;
		private static readonly Dictionary<string, Color> colours = new Dictionary<string, Color>();
		private static readonly Dictionary<string, string> texturePaths = new Dictionary<string, string>();
		private static readonly Dictionary<string, string> glowPaths = new Dictionary<string, string>();
		private static readonly Dictionary<string, float> numbers = new Dictionary<string, float>();
		private static readonly Dictionary<string, Texture2D> textureCache = new Dictionary<string, Texture2D>();
		private static readonly List<SkinFieldSet> game = new List<SkinFieldSet>();

		/// <summary>Full path of the file that was read; null when no running mod carries one.</summary>
		public static string Source
		{
			get
			{
				Load();
				return source;
			}
		}

		/// <summary>Why the file that was found could not be used; null when it was read, or when there is none.</summary>
		public static string Problem
		{
			get
			{
				Load();
				return problem;
			}
		}

		/// <summary>The look's own name, from &lt;name&gt;; null with no file.</summary>
		public static string Name
		{
			get
			{
				Load();
				return name;
			}
		}

		/// <summary>True when a file was found and read.</summary>
		public static bool Present
		{
			get
			{
				Load();
				return source != null && problem == null;
			}
		}

		public static IList<SkinFieldSet> Game
		{
			get
			{
				Load();
				return game;
			}
		}

		public static bool TryColour(string name, out Color colour)
		{
			Load();
			return colours.TryGetValue(name, out colour);
		}

		/// <summary>The named colour of the skin, or <paramref name="fallback"/> (the game's own colour) with no skin.</summary>
		public static Color Colour(string name, Color fallback)
		{
			Color c;
			return TryColour(name, out c) ? c : fallback;
		}

		public static float Number(string name, float fallback)
		{
			Load();
			float v;
			return numbers.TryGetValue(name, out v) ? v : fallback;
		}

		/// <summary>The content path that the home gives the named texture; null when the home does not name it.</summary>
		public static string TexturePath(string name)
		{
			Load();
			string p;
			return texturePaths.TryGetValue(name, out p) ? p : null;
		}

		/// <summary>The content path of the same picture with its light at full strength; null when the home names none.</summary>
		public static string GlowPath(string name)
		{
			Load();
			string p;
			return glowPaths.TryGetValue(name, out p) ? p : null;
		}

		/// <summary>The named texture; null when the home does not name it or no running mod carries the picture.
		/// Call on the main thread, after the game has loaded mod textures (a [StaticConstructorOnStartup] class or later).</summary>
		public static Texture2D Texture(string name)
		{
			Texture2D tex;
			if (textureCache.TryGetValue(name, out tex))
			{
				return tex;
			}
			string path = TexturePath(name);
			tex = path == null ? null : ContentFinder<Texture2D>.Get(path, false);
			textureCache[name] = tex;
			return tex;
		}

		/// <summary>"r,g,b" or "r,g,b,a", each 0 to 255.</summary>
		public static bool TryParseColour(string text, out Color colour)
		{
			colour = Color.white;
			if (text == null)
			{
				return false;
			}
			string[] parts = text.Split(',');
			if (parts.Length != 3 && parts.Length != 4)
			{
				return false;
			}
			var v = new float[4];
			v[3] = 255f;
			for (int i = 0; i < parts.Length; i++)
			{
				if (!float.TryParse(parts[i].Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) || v[i] < 0f || v[i] > 255f)
				{
					return false;
				}
			}
			colour = new Color(v[0] / 255f, v[1] / 255f, v[2] / 255f, v[3] / 255f);
			return true;
		}

		/// <summary>The last running mod that carries the home wins; inside a mod, its content folders in the game's own order.</summary>
		public static string FindFile()
		{
			List<ModContentPack> mods = LoadedModManager.RunningModsListForReading;
			for (int i = mods.Count - 1; i >= 0; i--)
			{
				foreach (string folder in mods[i].foldersToLoadDescendingOrder)
				{
					string p = Path.Combine(folder, RelPath);
					if (File.Exists(p))
					{
						return p;
					}
				}
			}
			return null;
		}

		public static void Load()
		{
			if (loaded)
			{
				return;
			}
			loaded = true;
			string path = null;
			try
			{
				path = FindFile();
				if (path == null)
				{
					return;
				}
				source = path;
				Read(File.ReadAllText(path));
			}
			catch (Exception e)
			{
				problem = e.GetType().Name + ": " + e.Message;
			}
			if (problem != null)
			{
				Clear();
				Log.Error("[SkinHome] " + path + " cannot be read, so the game keeps its own look: " + problem);
			}
		}

		private static void Clear()
		{
			name = null;
			colours.Clear();
			texturePaths.Clear();
			glowPaths.Clear();
			numbers.Clear();
			game.Clear();
		}

		/// <summary>Reads the text of a home file. Sets <see cref="Problem"/> at the first line that is wrong: a skin that
		/// is half read would paint half a look.</summary>
		public static void Read(string xml)
		{
			var doc = new XmlDocument();
			doc.LoadXml(xml);
			XmlElement root = doc.DocumentElement;
			if (root == null || root.Name != "Skin")
			{
				problem = "the root element is not <Skin>";
				return;
			}
			foreach (XmlNode n in root.ChildNodes)
			{
				if (n.NodeType != XmlNodeType.Element)
				{
					continue;
				}
				switch (n.Name)
				{
					case "name":
						name = n.InnerText.Trim();
						break;
					case "colours":
						foreach (XmlNode c in n.ChildNodes)
						{
							if (c.NodeType != XmlNodeType.Element)
							{
								continue;
							}
							Color col;
							if (!TryParseColour(c.InnerText, out col))
							{
								problem = "colour <" + c.Name + "> is not r,g,b or r,g,b,a (0 to 255): '" + c.InnerText + "'";
								return;
							}
							colours[c.Name] = col;
						}
						break;
					case "textures":
						foreach (XmlNode t in n.ChildNodes)
						{
							if (t.NodeType == XmlNodeType.Element)
							{
								texturePaths[t.Name] = t.InnerText.Trim();
								XmlNode glow = t.Attributes.GetNamedItem("glow");
								if (glow != null)
								{
									glowPaths[t.Name] = glow.Value.Trim();
								}
							}
						}
						break;
					case "numbers":
						foreach (XmlNode t in n.ChildNodes)
						{
							if (t.NodeType != XmlNodeType.Element)
							{
								continue;
							}
							float v;
							if (!float.TryParse(t.InnerText.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out v))
							{
								problem = "number <" + t.Name + "> is not a number: '" + t.InnerText + "'";
								return;
							}
							numbers[t.Name] = v;
						}
						break;
					case "game":
						foreach (XmlNode li in n.ChildNodes)
						{
							if (li.NodeType != XmlNodeType.Element)
							{
								continue;
							}
							var set = new SkinFieldSet();
							foreach (XmlNode p in li.ChildNodes)
							{
								if (p.NodeType != XmlNodeType.Element)
								{
									continue;
								}
								string v = p.InnerText.Trim();
								if (p.Name == "field") set.field = v;
								else if (p.Name == "colour") set.colour = v;
								else if (p.Name == "texture") set.texture = v;
								else if (p.Name == "solid") set.solid = v;
							}
							int kinds = (set.colour != null ? 1 : 0) + (set.texture != null ? 1 : 0) + (set.solid != null ? 1 : 0);
							if (set.field.NullOrEmpty() || kinds != 1)
							{
								problem = "a <game> line needs one <field> and one of <colour>, <texture>, <solid>: '" + li.InnerXml + "'";
								return;
							}
							game.Add(set);
						}
						break;
				}
			}
			// every name that a <game> line uses is in the home: a wrong name is a fault of the file, found at the read
			foreach (SkinFieldSet set in game)
			{
				string colourName = set.colour ?? set.solid;
				if (colourName != null && !colours.ContainsKey(colourName))
				{
					problem = "<game> field " + set.field + " asks for colour '" + colourName + "', which <colours> does not name";
					return;
				}
				if (set.texture != null && !texturePaths.ContainsKey(set.texture))
				{
					problem = "<game> field " + set.field + " asks for texture '" + set.texture + "', which <textures> does not name";
					return;
				}
			}
		}
	}
}
