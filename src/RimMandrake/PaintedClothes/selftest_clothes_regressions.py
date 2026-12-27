#!/usr/bin/env python3
"""Offline regressions for the settings, picture checks and clothes tools."""
import contextlib
import io
import json
import multiprocessing
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import selftest_painted_clothes as selftest
import dress
import live_looks


class ClothesRegressions(unittest.TestCase):
    def test_settings_keep_edits_pending_until_close(self):
        code = (selftest.HERE / "Source/RM_PaintedClothesMod.cs").read_text()
        window, close = code.split("public override void WriteSettings()", 1)
        for value in ("fold", "round"):
            self.assertNotIn(f"PaintedClothesSettings.{value} = ", window)
            self.assertIn(f"PaintedClothesSettings.{value} = ", close)

    def test_shared_path_loads_mask_without_consulting_first_shader(self):
        code = (selftest.HERE / "Source/RM_Wardrobe.cs").read_text()

        def section(start, end):
            return start + code.split(start, 1)[1].split(end, 1)[0]

        # Run the production routing, cache, and publication with in-memory textures.
        # The worker returns the fixture pixels so this case does not depend on line detection.
        wardrobe = "".join((
            section("private const string Ours", "public static string Status"),
            section("private static void AfterGetter", "private static Dictionary<string, Texture2D> Mine"),
            section("private static Garment Start", "private static void Work"),
            section("private static void Finish", "private static Picture Read"),
        ))
        harness = r"""
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using Picture = System.String;
using Texture2D = System.String;
using Shader = System.String;

static class PaintedClothesSettings
{
    public const bool painted = false, takeLinesOff = true;
    public const float fold = .35f, round = .3f;
    public static readonly HashSet<string> leftAlone = new();
}
static class Unline
{
    public record Result(float Width, Picture Image, Picture Mask);
}
class ModContentPack { public string PackageId; }
class BodyType { public string defName; }
class Story { public BodyType bodyType; }
class Pawn { public Story story; }
class Apparel { public Pawn Wearer; }
static class PaintedPeople
{
    public static bool Torso(Pawn p) => false;
    public static bool Head(Pawn p) => false;
}
static class ShaderDatabase
{
    public const string Cutout = "plain", CutoutComplex = "masked";
}
class Graphic_Multi
{
    public string path, Shader;
    public int drawSize, color, colorTwo;
    public Texture2D Mask;
}
record ApparelGraphicRecord(Graphic_Multi graphic, Apparel sourceApparel);
static class GraphicDatabase
{
    public static Graphic_Multi Get<T>(string path, Shader shader, int size, int color, int colorTwo)
        => new() { path = path, Shader = shader,
            Mask = shader == ShaderDatabase.CutoutComplex ? Wardrobe.Texture(path + "_southm") : null };
}
static class FixtureExtensions
{
    public static bool NullOrEmpty(this string s) => string.IsNullOrEmpty(s);
}
static class Log
{
    public static void ErrorOnce(string message, int key) => throw new Exception(message);
}
static class Wardrobe
{
    public const string LogTag = "[wardrobe fixture]";
    private static readonly Dictionary<string, Texture2D> Mine = new();
    private static readonly Dictionary<string, Texture2D> Original = new()
        { ["coat_south"] = "coat pixels", ["coat_southm"] = "mask pixels" };
    public static Texture2D Texture(string path) => Mine.GetValueOrDefault(path);
    private static Texture2D Tex(string path) => Original.GetValueOrDefault(path);
    private static ModContentPack Owner(string path) => null;
    private static Picture Read(Texture2D texture) => texture;
    private static Texture2D Write(Picture picture, string name) => picture;
    private static void Work(Job job) => job.Done = job.Image.Zip(job.Mask,
        (image, mask) => new Unline.Result(1, image, mask)).ToArray();

    private static ApparelGraphicRecord Get(string shader)
    {
        var record = new ApparelGraphicRecord(new Graphic_Multi { path = "coat", Shader = shader }, null);
        AfterGetter(null, false, true, ref record);
        return record;
    }
    public static void Main()
    {
        var first = Get(ShaderDatabase.Cutout).graphic;
        var second = Get(ShaderDatabase.CutoutComplex).graphic;
        if (first.path == "coat" || second.path != first.path)
            throw new Exception("Expected both shaders to use the same converted texture path");
        if (second.Mask != "mask pixels")
            throw new Exception("The second shader did not receive the fixture mask");
    }
""" + wardrobe + "}"
        dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet")
        env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
        sdk = subprocess.check_output([dotnet, "--version"], text=True, env=env).strip()
        framework = f"net{sdk.split('.')[0]}.0"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Program.cs").write_text(harness)
            (root / "WardrobeTest.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
                f'<OutputType>Exe</OutputType><TargetFramework>{framework}</TargetFramework>'
                '</PropertyGroup></Project>'
            )
            run = subprocess.run([dotnet, "run", "--project", str(root)], capture_output=True, text=True, env=env)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_picture_check_rejects_gray_outline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "worn_looks.json").write_text(json.dumps({"Coat": {"Male": ["south"]}}))
            textures = root / "Textures/RM_PaintedClothes"
            textures.mkdir(parents=True)
            image = Image.new("RGBA", (512, 512))
            ImageDraw.Draw(image).rectangle((100, 100, 400, 400), fill=(200, 200, 200, 255),
                                            outline=(40, 40, 40, 255), width=12)
            image.save(textures / "Coat_Male_south.png")
            with patch.object(selftest, "HERE", root), patch.object(selftest, "fails", []), contextlib.redirect_stdout(io.StringIO()):
                selftest.pictures()
                self.assertEqual(selftest.fails, ["no black outline"])

    def test_preview_layers_follow_apparel_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("Male_south", "man_south", "Coat_Male_south", "Shirt_Male_south"):
                file = root / (("bodies/" if name == "Male_south" else "") + name + ".png")
                file.parent.mkdir(exist_ok=True)
                file.touch()
            rows = {
                name: {"path": path, "head": False, "kind": "worn", "layers": [layer],
                       "pictures": {"Male": {"south": {}}}}
                for name, path, layer in (("Apparel_Duster", "Coat", "Shell"),
                                          ("Apparel_BasicShirt", "Shirt", "OnSkin"))
            }
            def image(file):
                colors = {"Coat": "red", "Shirt": "blue"}
                return Image.new("RGBA", (512, 512), colors.get(file.stem.split("_")[0], (0, 0, 0, 0)))
            with patch.object(dress, "P", root), patch.object(dress, "big", image):
                preview = dress.person("man/Male:duster+shirt", "south", rows, root, False)
            self.assertEqual(preview.getpixel((100, 200)), (255, 0, 0, 255))

    def test_batch_fit_honors_explicit_version(self):
        versions = {}
        class Pool:
            def __init__(self, workers): pass
            def __enter__(self): return self
            def __exit__(self, *exc): pass
            def starmap(self, fn, rows, chunksize):
                args = next(row for row in rows if row[0] == "flakvest")
                with patch.dict(fn.__globals__, {
                    "fit": lambda slug, ver, out: versions.update({slug: ver}),
                    "painted_people": lambda *args: None,
                }):
                    fn(*args)

        import orders
        path = Path(dress.__file__).with_name("fit.py")
        with patch.object(orders, "garments", return_value={}), patch.object(multiprocessing, "Pool", Pool):
            with patch.object(sys, "argv", [str(path), "all", "--v", "v1"]), self.assertRaises(SystemExit):
                runpy.run_path(str(path), run_name="__main__")
        self.assertEqual(versions, {"flakvest": "v1"})

    def test_black_silhouette_returns_original_pixels(self):
        image = Image.new("RGBA", (128, 128))
        ImageDraw.Draw(image).ellipse((20, 20, 108, 108), fill=(0, 0, 0, 255))
        result, width = selftest.unline(image, form=.3)
        self.assertEqual((result.size, width), (image.size, 0))
        self.assertEqual(result.tobytes(), image.tobytes())

    def test_rim_covers_thin_skin_and_leaves_open_fronts(self):
        import numpy as np
        import fit
        body = np.zeros((512, 512), bool)
        body[100:400, 150:360] = True
        coat = Image.new("RGBA", (512, 512))
        draw = ImageDraw.Draw(coat)
        draw.rectangle((150, 100, 353, 399), fill=(200, 200, 200, 255))      # a strip of skin 6 wide at the right
        draw.rectangle((230, 100, 270, 399), fill=(0, 0, 0, 0))              # an open front
        done, mask = fit.rim((coat, None), body)
        alpha = np.asarray(done)[..., 3]
        self.assertIsNone(mask)
        self.assertGreater(alpha[250, 356], 200)
        self.assertEqual(alpha[250, 250], 0)
        jacket = Image.new("RGBA", (512, 512))
        ImageDraw.Draw(jacket).rectangle((150, 100, 359, 330), fill=(200, 200, 200, 255))      # the belly under it stays bare
        self.assertEqual(np.asarray(fit.rim((jacket, None), body)[0])[370, 250, 3], 0)

    def test_closed_garment_reaches_the_chest_and_a_cape_lies_lower(self):
        import numpy as np
        import fit
        body = np.zeros((512, 512), bool)
        body[200:400, 200:340] = True
        cloth = np.zeros((512, 512, 4), np.float32)
        cloth[200:400, 200:310] = 255
        self.assertEqual(cloth[300, 335, 3], 0)
        self.assertGreater(fit.to_front(cloth, body)[300, 335, 3], 200)
        low = fit.lower(cloth, 30)[..., 3]
        self.assertEqual((low[215, 250], low[245, 250] > 200, low[399, 250] > 200), (0, True, True))

    def test_no_half_clear_patch_stays_inside_the_cloth(self):
        import numpy as np
        import fit
        body = np.zeros((512, 512), bool)
        body[100:400, 150:360] = True
        cloth = np.zeros((512, 512, 4), np.uint8)
        cloth[100:400, 150:360] = 255
        cloth[200:240, 200:240, 3] = 130
        cloth[100:400, 359, 3] = 130
        alpha = np.asarray(fit.solid(Image.fromarray(cloth, "RGBA"), body))[..., 3]
        self.assertEqual((alpha[220, 220], alpha[300, 359], alpha[50, 50]), (255, 130, 0))

    def test_plain_kids_pass_dresses_children(self):
        calls = []
        def sc(cls, method, args):
            calls.append((method, args))
            return f"ids=p{len(calls)}" if method == "Three" else "dressed;"
        bridge = types.SimpleNamespace(call=lambda *a, **kw: None, sc=sc)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wear = root / "wear.json"
            wear.write_text(json.dumps({"kidshirt": {"wear": "Apparel_KidShirt", "set": "kids"}}))
            with patch.dict(sys.modules, rbpy=bridge), patch.dict(os.environ, WG=tmp, GD=tmp):
                with patch.object(live_looks.time, "sleep"), patch.object(live_looks, "open", return_value=io.StringIO(), create=True), contextlib.redirect_stdout(io.StringIO()):
                    live_looks.film(wear, tmp, root, ["kids:plain"])
        stock = {f"p{i}" for i, (m, a) in enumerate(calls, 1) if m == "Three" and "_AverageNormal|" in a}
        children = {p for m, a in calls if m == "Child" for p in a.split(",")}
        dressed = {p for m, a in calls if m == "Dress" for p in a.split("|")[0].split(",")}
        self.assertTrue(dressed)
        self.assertEqual(dressed, stock & children)
        self.assertEqual({a.partition("|")[2] for m, a in calls if m == "Dress"}, {"Apparel_KidShirt"})


if __name__ == "__main__":
    unittest.main()
