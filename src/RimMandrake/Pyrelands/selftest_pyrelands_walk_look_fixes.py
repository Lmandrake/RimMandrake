#!/usr/bin/env python3
"""selftest_pyrelands_walk_look_fixes.py - offline player-truth checks for Pyrelands walk_look arrival_3 art fixes.

No game, no bridge. Verifies:
- Ashwallow_{north,south,east}.png have no cropped straight horizontal bottom edge and pass facing_scale_lint.
- RM_FE_EmberGrass{A,B,C}.png share one painterly no-outline warm ember-grass style and wither_look_gen.py --check is green.
- RM_FE_ScorchFruitPod{A,B,C,D}.png have clean halo-free alpha on dark ash and no baked pale/wide ash mound underneath.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "art"))
import facing_scale_lint as fsl  # noqa: E402

TEX = os.path.join(HERE, "Textures")
FAILS = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def t_ashwallow_bottom_contour():
    folder = os.path.join(TEX, "Things", "Pawn", "Animal", "Pyrelands", "Ashwallow")
    files = {f: os.path.join(folder, f"Ashwallow_{f}.png") for f in ("north", "south", "east")}
    for facing, path in files.items():
        check(f"ashwallow_{facing}_exists", os.path.isfile(path), path)
        if not os.path.isfile(path):
            continue
        arr = np.array(Image.open(path).convert("RGBA"))
        a = arr[..., 3]
        ys = [int(np.where(a[:, x] > 40)[0][-1]) for x in range(a.shape[1]) if (a[:, x] > 40).any()]
        ys = np.array(ys)
        ymax = int(ys.max())
        run = best = 0
        for y in ys:
            if y >= ymax - 1:
                run += 1
                best = max(best, run)
            else:
                run = 0
        frac = best / max(1, len(ys))
        check(
            f"ashwallow_{facing}_no_straight_bottom_crop",
            frac <= 0.30,
            f"max_flat_run={best}/{len(ys)} ({frac:.3f}) > 0.30 at ymax={ymax}",
        )
        # Pyrelands walk_look arrival 4, station 2: a 1-2px alpha trim still reads as a straight horizontal crop
        # when >= 70% of the creature's width sits within 4px of ymax; feet/chin must form a real organic contour.
        flat_band = float(np.mean(ys >= ymax - 4))
        check(
            f"ashwallow_{facing}_organic_bottom_relief",
            flat_band <= 0.60,
            f"within_4px_of_ymax={flat_band:.3f} (want <= 0.60) at ymax={ymax}",
        )
    truth = fsl.truth(files, "elevation", "quadruped")
    check("ashwallow_facing_scale_lint_ok", truth.get("verdict") == "ok", str(truth))


def t_ember_grass_cohesion_and_wither():
    folder = os.path.join(TEX, "Things", "Plant", "RM_FE_EmberGrass")
    for suffix in ("A", "B", "C"):
        path = os.path.join(folder, f"RM_FE_EmberGrass{suffix}.png")
        check(f"ember_grass_{suffix}_exists", os.path.isfile(path), path)
        if not os.path.isfile(path):
            continue
        im = Image.open(path).convert("RGBA")
        check(f"ember_grass_{suffix}_256_rgba", im.size == (256, 256), str(im.size))
        arr = np.array(im, dtype=np.float32)
        rgb, a = arr[..., :3], arr[..., 3]
        fg = a > 128
        luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
        # Cartoon black-outlined sprites carry a heavy dark-black stroke (>= 12% of foreground with luma < 35).
        dark_stroke_frac = float(np.mean(luma[fg] < 35)) if fg.any() else 1.0
        check(
            f"ember_grass_{suffix}_no_cartoon_black_outline",
            dark_stroke_frac < 0.10,
            f"dark_luma<35_frac={dark_stroke_frac:.3f}",
        )
        # Warm orange-amber ember grass: mean(R - B) well above neutral grey/straw.
        warmth = float(np.mean(rgb[fg, 0] - rgb[fg, 2])) if fg.any() else 0.0
        check(
            f"ember_grass_{suffix}_warm_ember_palette",
            warmth > 35.0,
            f"mean(R-B)={warmth:.1f}",
        )
    r = subprocess.run(
        [sys.executable, os.path.join(HERE, "wither_look_gen.py"), "--check"],
        capture_output=True, text=True, cwd=REPO,
    )
    check("ember_grass_wither_look_gen_up_to_date", r.returncode == 0, (r.stdout + r.stderr).strip())


def t_scorch_fruit_clean_pods_no_mound():
    folder = os.path.join(TEX, "Things", "Plant", "RM_FE_ScorchFruitPod")
    aspects = []
    foot_ratios = []
    for suffix in ("A", "B", "C", "D"):
        path = os.path.join(folder, f"RM_FE_ScorchFruitPod{suffix}.png")
        check(f"scorch_fruit_{suffix}_exists", os.path.isfile(path), path)
        if not os.path.isfile(path):
            continue
        im = Image.open(path).convert("RGBA")
        check(f"scorch_fruit_{suffix}_256_rgba", im.size == (256, 256), str(im.size))
        arr = np.array(im, dtype=np.float32)
        rgb, a = arr[..., :3], arr[..., 3]
        luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]

        # Halo-free alpha edge on dark ash.
        translucent = a < 250
        padded = np.pad(translucent, 1, constant_values=True)
        touches_translucent = (padded[:-2, 1:-1] | padded[2:, 1:-1]
                               | padded[1:-1, :-2] | padded[1:-1, 2:])
        border = (a > 0) & (translucent | touches_translucent)
        white_pct = float(np.mean(luma[border] > 200)) * 100.0 if border.any() else 0.0
        check(
            f"scorch_fruit_{suffix}_no_white_matte_halo",
            white_pct < 2.0,
            f"white_border_pct={white_pct:.2f}%",
        )

        # No wide pale whitish-pink ash mound baked under the pod.
        ys = np.where((a > 40).any(axis=1))[0]
        xs = np.where((a > 40).any(axis=0))[0]
        y0, y1 = int(ys[0]), int(ys[-1])
        h = y1 - y0 + 1
        w = int(xs[-1] - xs[0] + 1)
        aspects.append(w / max(1.0, float(h)))
        foot_rows = range(y1 - max(1, int(h * 0.06)), y1 + 1)
        foot_ratios.append(float(np.mean([(a[y] > 40).sum() for y in foot_rows])) / max(1, w))
        bot_slice = slice(y1 - int(h * 0.22), y1 + 1)
        bot_fg = a[bot_slice] > 128
        bot_rgb = rgb[bot_slice]
        bot_luma = luma[bot_slice]
        bot_sat = (bot_rgb.max(axis=-1) - bot_rgb.min(axis=-1)) / np.maximum(bot_rgb.max(axis=-1), 1.0)
        pale_bot_pct = float(np.mean((bot_luma[bot_fg] > 150) & (bot_sat[bot_fg] < 0.35))) * 100.0 if bot_fg.any() else 0.0
        widths = [(a[y] > 40).sum() for y in range(y0, y1 + 1)]
        bot12_w_ratio = float(np.mean(widths[-max(1, int(h * 0.12)):])) / max(1, max(widths))
        check(
            f"scorch_fruit_{suffix}_no_pale_ash_mound",
            pale_bot_pct < 2.0 and bot12_w_ratio < 0.42,
            f"pale_bot_pct={pale_bot_pct:.1f}% bot12_w_ratio={bot12_w_ratio:.3f}",
        )

    # All four variants belong to one cohesive plant species: consistent aspect ratio and grounded root foot width
    # (Pyrelands walk_look arrival 3, station 3: mismatched teardrop/round/pumpkin designs and stalks vs rosettes).
    if len(aspects) == 4:
        aspect_spread = max(aspects) - min(aspects)
        foot_spread = max(foot_ratios) - min(foot_ratios)
        check(
            "scorch_fruit_variants_share_one_silhouette_and_foot",
            aspect_spread <= 0.08 and foot_spread <= 0.08,
            f"aspect_spread={aspect_spread:.3f} (want <=0.08), foot_spread={foot_spread:.3f} (want <=0.08)",
        )

    # ScorchFruit.xml carries a real grounded shadow volume (not the near-invisible 0.1 cube).
    xml_text = open(os.path.join(HERE, "Defs", "ThingDefs_ScorchFruit", "ScorchFruit.xml"), encoding="utf-8").read()
    check(
        "scorch_fruit_def_has_visible_shadow_volume",
        "(0.1, 0.2, 0.1)" not in xml_text and "<shadowData>" in xml_text and "<offset>" in xml_text,
        "ScorchFruit.xml still has tiny (0.1, 0.2, 0.1) shadowData",
    )


def t_deep_ash_dusted_grass_look():
    """Pyrelands walk_look arrival 4, station 8: grass under deep fallen ash (>= 0.35) renders its baked _AshDusted look
    (lower base submerged in ash, upper blades dusted grey with warm ember tips still readable), reading Ignition's single store."""
    r = subprocess.run(
        [sys.executable, os.path.join(HERE, "ash_dusted_look_gen.py"), "--check"],
        capture_output=True, text=True, cwd=REPO,
    )
    check("ember_grass_ash_dusted_gen_up_to_date", r.returncode == 0, (r.stdout + r.stderr).strip())

    clean_dir = os.path.join(TEX, "Things", "Plant", "RM_FE_EmberGrass")
    dust_dir = os.path.join(TEX, "Things", "Plant", "RM_FE_EmberGrass_AshDusted")
    for suffix in ("A", "B", "C"):
        c_path = os.path.join(clean_dir, f"RM_FE_EmberGrass{suffix}.png")
        d_path = os.path.join(dust_dir, f"RM_FE_EmberGrass{suffix}_AshDusted.png")
        check(f"ember_grass_{suffix}_ash_dusted_exists", os.path.isfile(d_path), d_path)
        if not (os.path.isfile(c_path) and os.path.isfile(d_path)):
            continue
        c_arr = np.array(Image.open(c_path).convert("RGBA"), dtype=np.float32)
        d_arr = np.array(Image.open(d_path).convert("RGBA"), dtype=np.float32)
        c_fg = c_arr[..., 3] > 128
        d_fg = d_arr[..., 3] > 128
        c_ybot = int(np.where(c_fg.any(axis=1))[0][-1])
        d_ybot = int(np.where(d_fg.any(axis=1))[0][-1])
        # Lower clump buried under deep ash so the ash blanket shows generously around emerging stems.
        check(
            f"ember_grass_{suffix}_ash_dusted_base_submerged",
            d_ybot <= c_ybot - 45,
            f"dusted ybot={d_ybot} vs clean ybot={c_ybot}",
        )
        # Visibly less orange saturation / more ash-grey than fresh clean grass, while retaining warm tips.
        c_warm = float(np.mean(c_arr[c_fg, 0] - c_arr[c_fg, 2]))
        d_warm = float(np.mean(d_arr[d_fg, 0] - d_arr[d_fg, 2]))
        check(
            f"ember_grass_{suffix}_ash_dusted_visibly_frosted_yet_legible",
            10.0 <= d_warm <= c_warm * 0.65,
            f"dusted warmth={d_warm:.1f} vs clean={c_warm:.1f}",
        )

    comp_cs = open(os.path.join(HERE, "Source", "CompWithersUnderRoof.cs"), encoding="utf-8").read()
    staged_cs = open(os.path.join(HERE, "Source", "PlantGrowthStages.cs"), encoding="utf-8").read()
    bridge_cs = open(os.path.join(HERE, "Source", "PyrelandsIgnitionBridge.cs"), encoding="utf-8").read()
    check(
        "deep_ash_plant_look_wired_via_ignition_single_store",
        "class RM_DeepAshPlantLook" in comp_cs
        and "PyrelandsIgnitionBridge.AshDepthAt" in comp_cs
        and "RM_DeepAshPlantLook.Apply" in comp_cs
        and "RM_DeepAshPlantLook.Apply" in staged_cs
        and "MapMeshFlagDefOf.Things" in bridge_cs,
        "RM_DeepAshPlantLook not wired across CompWithersUnderRoof.cs, PlantGrowthStages.cs, and PyrelandsIgnitionBridge.cs",
    )


def main():
    for fn in (
        t_ashwallow_bottom_contour,
        t_ember_grass_cohesion_and_wither,
        t_scorch_fruit_clean_pods_no_mound,
        t_deep_ash_dusted_grass_look,
    ):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            check(fn.__name__[2:], False, f"raised {type(e).__name__}: {e}")
    print("selftest_pyrelands_walk_look_fixes: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
