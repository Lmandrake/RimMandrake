#!/usr/bin/env python3
"""Bake deep-ash-dusted grass sprites (RM_FE_EmberGrass_AshDusted, etc.) from living grass sprites.

Why baked textures and not a material tint or ground-layer change:
- RimWorld's Plant.Print uses 'Custom/Plant cutout', which ignores material colour, and Ignition's
  SectionLayer_RMAshCover draws at FloorEmplacement below AltitudeLayer.Plant so grass stays visible
  under ordinary ash (bar grass_still_seen_under_ash).
- Under deep fallen ash (>= BuryDepth 0.35, below EmberGrass hideAtSnowOrSandDepth 0.80), bright
  unmodified tufts read as pasted on top of the ash (Pyrelands walk_look arrival 4, station 8).
- Baking a sibling _AshDusted folder (read by RM_DeepAshPlantLook via Ignition's single ashDepth
  store, zero second ash store) buries the lower ~36% of each tuft under an irregular ash line
  (alpha=0 for Cutout) so the deep ash cover shows cleanly around emerging stems, coats the
  emergence zone in powdery ash grey matching RM_AshCoverLook.Grey (0.58), and dusts upper blades
  while keeping unmistakable warm amber-orange grass tips and bunchgrass silhouette.

    python3 src/RimMandrake/Pyrelands/ash_dusted_look_gen.py          # write & install via art ledger
    python3 src/RimMandrake/Pyrelands/ash_dusted_look_gen.py --check  # exit 1 when any output is missing or stale
    python3 src/RimMandrake/Pyrelands/ash_dusted_look_gen.py --preview /tmp/preview.png
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TEX = os.path.join(HERE, "Textures")
REASON = "script:src/RimMandrake/Pyrelands/ash_dusted_look_gen.py"
SUFFIX = "_AshDusted"

# Every living grass graphic path that RM_DeepAshPlantLook can render under deep fallen ash.
SOURCES = (
    "Things/Plant/RM_FE_EmberGrass",
    "Things/Plant/RM_FE_Quickgrass",
    "Things/Plant/RM_FE_QuickgrassStages/Half",
    "Things/Plant/RM_FE_QuickgrassStages/Sprout",
)

# Ash powder colour in sRGB 0..1 matching Ignition's RM_AshCoverLook (Grey=0.58, Warm=0.015), slightly lifted
# so the ash coat on sunlit blades matches the fallen ash blanket around the stems.
ASH_RGB = np.array([0.64, 0.625, 0.60], dtype=np.float64)


def bake_ash_dusted(img, seed=7):
    """Pure: living grass RGBA PIL image -> deep-ash-dusted, half-buried RGBA PIL image."""
    arr = np.asarray(img.convert("RGBA"), dtype=np.float64) / 255.0
    h, w = arr.shape[:2]
    rgb = arr[..., :3]
    a = arr[..., 3]
    fg = a > 0.5
    if not fg.any():
        return img.convert("RGBA")

    ys, xs = np.nonzero(fg)
    y_top, y_bot = float(ys.min()), float(ys.max())
    span = max(1.0, y_bot - y_top)

    # Deterministic granular noise field for organic burial line and powdery ash dusting.
    rng = np.random.default_rng(seed)
    coarse_1d = rng.normal(0.0, 1.0, size=w)
    k = np.hanning(31)
    k /= k.sum()
    wave = np.convolve(np.pad(coarse_1d, 15, mode="edge"), k, mode="valid")
    wave = wave / (np.std(wave) + 1e-6)

    fine_2d = rng.random((h // 2 + 1, w // 2 + 1))
    fine_2d = np.asarray(
        Image.fromarray((fine_2d * 255).astype(np.uint8))
        .resize((w, h), Image.BICUBIC)
        .filter(ImageFilter.GaussianBlur(0.8)),
        dtype=np.float64,
    ) / 255.0

    # 1. Submerge the bottom ~34% of the tuft under deep ash (Cutout alpha=0 below organic wavy burial line)
    #    so the deep fallen ash layer underneath shows generously around the emerging upper blades.
    rows = np.arange(h, dtype=np.float64)[:, None]
    bury_row = y_bot - span * (0.34 + 0.040 * wave[None, :] + 0.020 * (fine_2d - 0.5))
    submerged = rows > bury_row
    out_a = np.where(submerged, 0.0, a)

    # Remove tiny disconnected blade-tip islands (< 25 px) clipped off by the burial line so no stray specks float.
    solid_mask = out_a > 0.5
    visited = np.zeros_like(solid_mask, dtype=bool)
    for sy, sx in zip(*np.nonzero(solid_mask)):
        if visited[sy, sx]:
            continue
        stack = [(int(sy), int(sx))]
        visited[sy, sx] = True
        comp = []
        while stack:
            cy, cx = stack.pop()
            comp.append((cy, cx))
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and solid_mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        if len(comp) < 25:
            for cy, cx in comp:
                out_a[cy, cx] = 0.0

    # 2. Height fraction above the ash burial line: 0 right where stems emerge from ash, 1 at top tips.
    above_ash = np.clip((bury_row - rows) / max(1.0, 0.66 * span), 0.0, 1.0)

    # 3. Open-sky exposure above each pixel (blades facing skyward catch thicker fallen ash caps).
    solid = (out_a > 0.5).astype(np.float64)
    sky_above = np.zeros((h, w), dtype=np.float64)
    for d in range(1, 10):
        shifted = np.zeros_like(solid)
        shifted[d:, :] = solid[:-d, :]
        sky_above += (1.0 - shifted) / 9.0
    sky_cap = np.clip((sky_above - 0.35) / 0.45, 0.0, 1.0)

    # 4. Blend factor toward powdery ash grey:
    #    - Very heavy (0.80 -> 0.52) at the emergence zone so bases blend into the pale ash blanket.
    #    - Moderate-heavy powdery coat (0.38..0.64) across mid-blades & sky-facing caps, leaving warm
    #      muted amber-orange blade tips and seed heads clearly legible as standing ember grass at play zoom.
    emerge_coat = np.clip(1.0 - above_ash / 0.32, 0.0, 1.0)
    grit_speck = np.clip((fine_2d - 0.44) / 0.44, 0.0, 1.0)
    ash_blend = np.clip(
        0.30 + 0.48 * emerge_coat + 0.22 * sky_cap + 0.16 * grit_speck,
        0.0,
        0.82,
    )
    # Slightly reduce coat at the topmost 20% of bright seed plumes so warm ember tips still read clearly at play zoom.
    tip_relief = np.clip((above_ash - 0.76) / 0.24, 0.0, 1.0)
    ash_blend = np.clip(ash_blend * (1.0 - 0.34 * tip_relief), 0.20, 0.82)

    # Shade the ash coat with the blade's own luminance so individual blades keep crisp 3D relief.
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    blade_shade = 0.78 + 0.38 * np.clip(lum, 0.0, 1.0) + 0.14 * (fine_2d - 0.5)
    ash_layer = np.clip(ASH_RGB[None, None, :] * blade_shade[..., None], 0.0, 1.0)

    # Also desaturate the underlying blade colour modestly so it sits naturally under heavy ash.
    desat_rgb = rgb * 0.78 + lum[..., None] * 0.22
    out_rgb = desat_rgb * (1.0 - ash_blend[..., None]) + ash_layer * ash_blend[..., None]
    out_rgb = np.where(out_a[..., None] > 1e-6, out_rgb, 0.0)

    out = np.dstack([out_rgb, out_a])
    return Image.fromarray(np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8), "RGBA")


def source_files(rel_path):
    d = os.path.join(TEX, rel_path)
    return sorted(
        f for f in os.listdir(d)
        if f.lower().endswith(".png") and os.path.isfile(os.path.join(d, f))
    )


def plan():
    """-> [(src_abs, dst_abs, seed)] for every deep-ash-dusted grass sprite."""
    rows = []
    for si, rel in enumerate(SOURCES):
        for fi, fname in enumerate(source_files(rel)):
            src = os.path.join(TEX, rel, fname)
            stem = fname[:-4]
            dst = os.path.join(TEX, rel + SUFFIX, f"{stem}{SUFFIX}.png")
            rows.append((src, dst, 100 * si + fi + 7))
    return rows


def write_preview(out_path):
    """Render side-by-side clean vs deep-ash-dusted EmberGrass over dark ash and pale ash cover."""
    rows = [r for r in plan() if "RM_FE_EmberGrass" in r[0]]
    w = 256 * len(rows)
    sheet = Image.new("RGBA", (w, 512), (48, 38, 30, 255))
    # Top row: clean grass on dark Pyrelands soil; Bottom row: ash-dusted grass on pale ash cover
    ash_bg = Image.new("RGBA", (w, 256), (146, 128, 112, 255))
    sheet.paste(ash_bg, (0, 256))
    for i, (src, _, seed) in enumerate(rows):
        base = Image.open(src).convert("RGBA")
        dusted = bake_ash_dusted(base, seed=seed)
        sheet.alpha_composite(base, (i * 256, 0))
        sheet.alpha_composite(dusted, (i * 256, 256))
    sheet.save(out_path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Exit 1 when any output is missing or stale.")
    ap.add_argument("--preview", help="Write a side-by-side preview PNG and exit.")
    ap.add_argument("--direct", action="store_true", help="Write generated images directly. Stale images still retire through the art ledger.")
    args = ap.parse_args(argv)

    if args.preview:
        write_preview(args.preview)
        print("wrote preview", args.preview)
        return 0

    rows = plan()
    expected = {dst for _, dst, _ in rows}
    orphans = []
    for source in SOURCES:
        target = source + SUFFIX
        if os.path.isdir(os.path.join(TEX, target)):
            orphans.extend(
                path for name in source_files(target)
                if (path := os.path.join(TEX, target, name)) not in expected
            )
    if args.check:
        stale = [os.path.relpath(path, REPO) for path in orphans]
        for src, dst, seed in rows:
            want = np.asarray(bake_ash_dusted(Image.open(src), seed=seed))
            if not os.path.isfile(dst) or not np.array_equal(np.asarray(Image.open(dst).convert("RGBA")), want):
                stale.append(os.path.relpath(dst, REPO))
        if stale:
            print("STALE:", ", ".join(stale))
            return 1
        print("OK: %d deep-ash-dusted grass sprites current" % len(rows))
        return 0

    sys.path.insert(0, os.path.join(HERE, "..", "Utils", "art"))
    import artledger  # noqa: E402  the only sanctioned writer into Textures (ART_VERSION_WRANGLING_1)

    for src, dst, seed in rows:
        img = bake_ash_dusted(Image.open(src), seed=seed)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if args.direct:
            img.save(dst)
        else:
            artledger.install_image(dst, img, reason=REASON)
        print("wrote", os.path.relpath(dst, REPO))
    for path in orphans:
        artledger.retire(path, reason=REASON)
        print("retired", os.path.relpath(path, REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
