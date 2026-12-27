using System;
using System.IO;
using RimMandrake.PaintedClothes;

// Runs the production Unline on every <name>.raw of a folder (int w, int h, RGBA rows from the top; <name>.mask.raw beside it
// is the mask) and writes <name>.out and <name>.mask.out (float line width first). selftest_painted_clothes.py makes and judges them.
internal static class Program
{
    private static Picture Load(string file)
    {
        using var r = new BinaryReader(File.OpenRead(file)); int w = r.ReadInt32(), h = r.ReadInt32();
        return new Picture(w, h, r.ReadBytes(w * h * 4));
    }

    private static void Save(string file, Picture p, float width)
    {
        using var o = new BinaryWriter(File.Create(file)); o.Write(width); o.Write(p.W); o.Write(p.H); o.Write(p.Rgba);
    }

    private static int Main(string[] args)
    {
        foreach (string file in Directory.GetFiles(args[0], "*.raw"))
        {
            if (file.EndsWith(".mask.raw")) continue;
            string stem = file.Substring(0, file.Length - 4), m = stem + ".mask.raw"; Picture mask = File.Exists(m) ? Load(m) : null;
            var t = System.Diagnostics.Stopwatch.StartNew();
            Unline.Result r = Unline.Run(Load(file), mask, .35f, .3f);
            Console.WriteLine(Path.GetFileName(stem) + ": line " + r.Width.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture) + ", " + t.ElapsedMilliseconds + " ms");
            Save(stem + ".out", r.Image, r.Width);
            if (r.Mask != null) Save(stem + ".mask.out", r.Mask, r.Width);
        }
        return 0;
    }
}
