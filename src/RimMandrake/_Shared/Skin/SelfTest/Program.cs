// SkinHome offline selftest: first question on Source, Name, or Problem triggers Load(); Clear() resets Name on error.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using RimMandrake.Shared;
using Verse;

namespace UnityEngine
{
    internal struct Color
    {
        public float r, g, b, a;
        public static readonly Color white = new Color(1f, 1f, 1f, 1f);
        public Color(float r, float g, float b, float a) { this.r = r; this.g = g; this.b = b; this.a = a; }
    }

    internal class Texture2D { }
}

namespace Verse
{
    internal class ModContentPack
    {
        public List<string> foldersToLoadDescendingOrder = new List<string>();
    }

    internal static class LoadedModManager
    {
        public static List<ModContentPack> RunningModsListForReading = new List<ModContentPack>();
    }

    internal static class ContentFinder<T> where T : class
    {
        public static T Get(string itemPath, bool reportFailure = true) => null;
    }

    internal static class Log
    {
        public static readonly List<string> Errors = new List<string>();
        public static void Error(string text) => Errors.Add(text);
    }

    internal static class GenText
    {
        public static bool NullOrEmpty(this string s) => string.IsNullOrEmpty(s);
    }
}

namespace RimMandrake.Shared.SelfTest
{
    internal static class Program
    {
        private const string ValidXml =
            "<Skin><name>Helm of the Utinni</name>" +
            "<colours><face>18,21,26,235</face></colours>" +
            "<textures><windowFrame>UI/RUT_Skin/WindowFrame</windowFrame></textures>" +
            "<numbers><windowFaceInset>8</windowFaceInset></numbers>" +
            "<game><li><field>Verse.Widgets.WindowBGFillColor</field><colour>face</colour></li></game></Skin>";

        private const string BrokenXml =
            "<Skin><name>Half Read</name>" +
            "<colours><face>999,0,0</face></colours></Skin>";

        private static string WriteTempMod(string xml)
        {
            string dir = Path.Combine(Path.GetTempPath(), "skinhome_test_" + Guid.NewGuid().ToString("N"));
            string skinDir = Path.Combine(dir, "Textures", "Skin");
            Directory.CreateDirectory(skinDir);
            if (xml != null)
            {
                File.WriteAllText(Path.Combine(skinDir, "skin.xml"), xml);
            }
            var pack = new ModContentPack();
            pack.foldersToLoadDescendingOrder.Add(dir);
            LoadedModManager.RunningModsListForReading.Add(pack);
            return dir;
        }

        private static int RunCase(string name)
        {
            string dir = null;
            try
            {
                if (name == "source_first")
                {
                    dir = WriteTempMod(ValidXml);
                    string src = SkinHome.Source;
                    if (src == null || !src.EndsWith("skin.xml"))
                    {
                        Console.WriteLine("FAIL source_first: SkinHome.Source was " + (src ?? "null"));
                        return 1;
                    }
                    return 0;
                }
                if (name == "name_first")
                {
                    dir = WriteTempMod(ValidXml);
                    string n = SkinHome.Name;
                    if (n != "Helm of the Utinni")
                    {
                        Console.WriteLine("FAIL name_first: SkinHome.Name was " + (n ?? "null"));
                        return 1;
                    }
                    return 0;
                }
                if (name == "problem_first_clears_name")
                {
                    dir = WriteTempMod(BrokenXml);
                    string prob = SkinHome.Problem;
                    if (prob == null)
                    {
                        Console.WriteLine("FAIL problem_first_clears_name: SkinHome.Problem was null");
                        return 1;
                    }
                    if (SkinHome.Name != null)
                    {
                        Console.WriteLine("FAIL problem_first_clears_name: SkinHome.Name was not cleared (" + SkinHome.Name + ")");
                        return 1;
                    }
                    if (SkinHome.Present)
                    {
                        Console.WriteLine("FAIL problem_first_clears_name: SkinHome.Present was true");
                        return 1;
                    }
                    return 0;
                }
                if (name == "absent")
                {
                    dir = WriteTempMod(null);
                    if (SkinHome.Source != null || SkinHome.Problem != null || SkinHome.Name != null || SkinHome.Present)
                    {
                        Console.WriteLine("FAIL absent: expected all null/false");
                        return 1;
                    }
                    return 0;
                }
                Console.WriteLine("FAIL unknown case: " + name);
                return 2;
            }
            finally
            {
                if (dir != null && Directory.Exists(dir))
                {
                    try { Directory.Delete(dir, true); } catch { }
                }
            }
        }

        private static int Main(string[] args)
        {
            if (args.Length == 1)
            {
                return RunCase(args[0]);
            }
            string exe = Process.GetCurrentProcess().MainModule.FileName;
            string dll = typeof(Program).Assembly.Location;
            bool isDotnetHost = Path.GetFileNameWithoutExtension(exe).Equals("dotnet", StringComparison.OrdinalIgnoreCase);
            int fails = 0;
            string[] cases = { "source_first", "name_first", "problem_first_clears_name", "absent" };
            foreach (string c in cases)
            {
                var psi = new ProcessStartInfo
                {
                    FileName = exe,
                    Arguments = isDotnetHost ? ("\"" + dll + "\" " + c) : c,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                };
                using (Process p = Process.Start(psi))
                {
                    string stdout = p.StandardOutput.ReadToEnd();
                    string stderr = p.StandardError.ReadToEnd();
                    p.WaitForExit();
                    if (p.ExitCode != 0)
                    {
                        fails++;
                        Console.Write(stdout);
                        if (!string.IsNullOrEmpty(stderr)) Console.Write(stderr);
                    }
                    else
                    {
                        Console.WriteLine("ok    " + c);
                    }
                }
            }
            Console.WriteLine(fails == 0 ? ("OK: " + cases.Length + "/" + cases.Length + " SkinHome checks passed")
                                         : ("FAIL: " + fails + " SkinHome check(s) failed"));
            return fails == 0 ? 0 : 1;
        }
    }
}
