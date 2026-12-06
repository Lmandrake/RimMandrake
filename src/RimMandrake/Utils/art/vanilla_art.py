#!/usr/bin/env python3
"""vanilla_art.py — read a RimWorld 1.7 base-game (Core or DLC) picture as a PNG, by its texPath.

    python3 src/RimMandrake/Utils/art/vanilla_art.py png Things/Item/Resource/Chemfuel [-o out.png]
    python3 src/RimMandrake/Utils/art/vanilla_art.py which Things/Item/Resource/Chemfuel
    python3 src/RimMandrake/Utils/art/vanilla_art.py ls Things/Pawn/Animal/Muffalo
    python3 src/RimMandrake/Utils/art/vanilla_art.py census          every texture entry joins and decodes? (slow)

Where RimWorld 1.7 (the Waylith engine, 1.7.5028) keeps its art, measured 2026-12-05 on SteveDesktop:
  Core   <install>/Assets.zip            entries Resources/Textures/<texPath>.<png|psd|jpg>.dds[.split]
  DLC    <install>/Data/<DLC>/Assets.zip entries Textures/<texPath>.<png|psd|jpg>.dds[.split]
The zip entries are zstd-compressed (zip method 93: Python 3.14 zipfile reads them). Each entry is a DX10 DDS
(148-byte header) with the full mip chain. The header also carries a channel swizzle (offset 32) and an alpha mode
(offset 144: 1 straight, 2 premultiplied, 3 opaque). A `.split` entry stores the BC7/BC1/BC4/BC5 blocks with the
endpoint and index bytes apart ("--split-blocks"); the game rebuilds the blocks at load. This module ports that
rebuild from the game's own code: Waylith.dll, Waylith.Graphics.Textures.DdsFile.TryJoin and
Waylith.Graphics.Textures.BlockCompression.Bc7StreamSplit.TryJoin. A raw `.split` payload handed to a DDS decoder
decodes to noise; that was the 1.7 "art archive" problem.

The install is the one RM_STEAMAPPS names (as gametex.py), else Steam's default on C:. Read only.
Boundary page: design/specs/2026-12-05-vanilla-art-reader/boundary.md.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import shutil
import struct
import sys
import time
import zipfile
from pathlib import Path

# numpy and Pillow load on first decode, so that a tool importing bundle_root() pays nothing for them.

STEAM = Path(os.environ.get("RM_STEAMAPPS") or "/mnt/c/Program Files (x86)/Steam/steamapps")
GAME = STEAM / "common" / "RimWorld"
# Load order of the packs: Core first, then the DLC in the game's own order. A DLC that ships a texPath also in Core
# wins, as a later content pack wins in ContentFinder.
DLC_ORDER = ("Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey")
SOURCE_EXTS = ("png", "psd", "jpg", "jpeg", "tga")

HEADER = 148
DDS_MAGIC = 0x20534444          # "DDS "
DX10 = 0x30315844               # "DX10"
BC7, BC1, DXT5, BC4, BC5, RGBA32, RGBA64, R8 = 98, 71, 77, 80, 83, 28, 11, 61
BLOCK_BYTES = {BC7: 16, BC1: 8, DXT5: 16, BC4: 8, BC5: 16}
PIXEL_BYTES = {RGBA32: 4, RGBA64: 8, R8: 1}
SPLITTABLE = (BC7, BC1, BC4, BC5)


class VanillaArtError(Exception):
    """A picture could not be read. The text names what was looked at."""


# ───────────────────────────────────────────────────────────── packs ──

def packs(game: Path | None = None) -> list[tuple[str, Path, str]]:
    """(label, zip path, entry prefix) of every pack, lowest priority first. Absent packs are left out."""
    game = Path(game) if game else GAME
    out = []
    core = game / "Assets.zip"
    if core.is_file():
        out.append(("Core", core, "Resources/Textures/"))
    for d in DLC_ORDER:
        z = game / "Data" / d / "Assets.zip"
        if z.is_file():
            out.append((d, z, "Textures/"))
    return out


_ZIPS: dict = {}
_NAMES: dict = {}


def _zip(path: Path) -> zipfile.ZipFile:
    z = _ZIPS.get(path)
    if z is None:
        z = _ZIPS[path] = zipfile.ZipFile(path)
    return z


def _texnames(label: str, path: Path, prefix: str) -> dict:
    """texPath (lower case) -> entry name, for one pack."""
    key = (path, prefix)
    if key not in _NAMES:
        m = {}
        for n in _zip(path).namelist():
            if not n.startswith(prefix):
                continue
            rest = n[len(prefix):]
            for suf in ("-premul.dds.split", ".dds.split", "-premul.dds", ".dds"):
                if rest.endswith(suf):
                    stem = rest[:-len(suf)]
                    base, dot, ext = stem.rpartition(".")
                    if dot and ext.lower() in SOURCE_EXTS:
                        stem = base
                    # the game prefers .dds.split over .dds (ContentPack.TryGetCurrentTextureEntry)
                    if stem.lower() not in m or suf.endswith(".split"):
                        m[stem.lower()] = n
                    break
        _NAMES[key] = m
    return _NAMES[key]


def which(texpath: str, game: Path | None = None) -> list[tuple[str, Path, str]]:
    """Every pack entry for this texPath, lowest priority first. The last one is the picture the game draws."""
    tp = texpath.replace("\\", "/").strip("/")
    for suf in SOURCE_EXTS:
        if tp.lower().endswith("." + suf):
            tp = tp[: -len(suf) - 1]
    hits = []
    for label, path, prefix in packs(game):
        e = _texnames(label, path, prefix).get(tp.lower())
        if e:
            hits.append((label, path, e))
    return hits


def ls(prefix: str, game: Path | None = None) -> list[tuple[str, str]]:
    """(pack, texPath) for every texture whose texPath starts with prefix (case-insensitive)."""
    p = prefix.replace("\\", "/").strip("/").lower()
    out = []
    for label, path, pre in packs(game):
        for low, entry in _texnames(label, path, pre).items():
            if low.startswith(p):
                stem = entry[len(pre):]
                for suf in ("-premul.dds.split", ".dds.split", "-premul.dds", ".dds"):
                    if stem.endswith(suf):
                        stem = stem[: -len(suf)]
                        break
                base, dot, ext = stem.rpartition(".")
                out.append((label, base if dot and ext.lower() in SOURCE_EXTS else stem))
    return sorted(out, key=lambda x: x[1].lower())


# ────────────────────────────────────────────────────── DDS header ──

def header(dds: bytes) -> dict:
    if len(dds) < HEADER or struct.unpack_from("<I", dds, 0)[0] != DDS_MAGIC or struct.unpack_from("<I", dds, 84)[0] != DX10:
        raise VanillaArtError("not a DX10 DDS (bad magic or no DX10 header)")
    h, w = struct.unpack_from("<ii", dds, 12)
    mips = max(1, struct.unpack_from("<i", dds, 28)[0])
    swz = struct.unpack_from("<I", dds, 32)[0]
    fmt = struct.unpack_from("<I", dds, 128)[0]
    alpha = struct.unpack_from("<I", dds, 144)[0]
    if fmt not in BLOCK_BYTES and fmt not in PIXEL_BYTES:
        raise VanillaArtError(f"DXGI format {fmt} is not one the game writes")
    return {"width": w, "height": h, "mips": mips, "swizzle": swz, "format": fmt, "alpha": alpha}


def level_length(w: int, h: int, fmt: int) -> int:
    if fmt in BLOCK_BYTES:
        return ((w + 3) // 4) * ((h + 3) // 4) * BLOCK_BYTES[fmt]
    return w * h * PIXEL_BYTES[fmt]


def chain_length(info: dict) -> int:
    return sum(level_length(max(1, info["width"] >> i), max(1, info["height"] >> i), info["format"])
               for i in range(info["mips"]))


# ───────────────────────────────────────────── the split rebuild (join) ──
# A port of Waylith.Graphics.Textures.BlockCompression.Bc7StreamSplit (TryJoin) and DdsFile.TryJoinFields.

BC7_ORDER = (9, 6, 10, 5, 1, 3, 4, 0, 2, 7, 8)
BC7_EP = (8, 8, 8, 8, 8, 9, 9, 8, 8, 6, 7)
BC7_IX = (8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 4)
M64 = (1 << 64) - 1


def _layout(count: int, per: list) -> tuple[list, list, int]:
    ep_at, ix_at = [0] * 11, [0] * 11
    n = count
    for c in BC7_ORDER:
        ep_at[c] = n
        n += per[c] * BC7_EP[c]
    for c in BC7_ORDER:
        ix_at[c] = n
        n += per[c] * BC7_IX[c]
    return ep_at, ix_at, n


def _join_rgb(e: bytes, position: int) -> int:
    b = e[2]
    g = (e[3] + b) & 0x7F
    vals = ((e[0] + b) & 0x7F, (e[1] + g) & 0x7F, b, g, (e[4] + b) & 0x7F, (e[5] + g) & 0x7F)
    out = 0
    for i, v in enumerate(vals):
        out |= v << (position + 7 * i)
    return out


def _unpad(p: int) -> int:
    return (p & 1) | ((p >> 1) & 0x7FFFFFFE)


def bc7_join(split: bytes, nblocks: int, want: int | None = None) -> bytes:
    """Rebuild the BC7 blocks. `want` < nblocks rebuilds only the first `want` (the top mip level): the layout check
    still reads every command byte."""
    if len(split) < nblocks:
        raise VanillaArtError("BC7 split payload shorter than its command bytes")
    cmds = split[:nblocks]
    per = [0] * 11
    for c in cmds:
        if c >= 11:
            raise VanillaArtError(f"BC7 split command byte {c} is out of range")
        per[c] += 1
    ep_at, ix_at, total = _layout(nblocks, per)
    if total != len(split):
        raise VanillaArtError(f"BC7 split payload is {len(split)} bytes; its commands lay out {total}")
    want = nblocks if want is None else min(want, nblocks)
    out = bytearray(want * 16)
    rd64 = lambda b, o: int.from_bytes(b[o:o + 8], "little")
    rd32 = lambda b, o: int.from_bytes(b[o:o + 4], "little")
    for j in range(want):
        c = cmds[j]
        e = split[ep_at[c]:ep_at[c] + BC7_EP[c]]
        x = split[ix_at[c]:ix_at[c] + BC7_IX[c]]
        ep_at[c] += BC7_EP[c]
        ix_at[c] += BC7_IX[c]
        if c == 6:
            lo = 0x40 | _join_rgb(e, 7) | (e[6] << 49) | (e[7] << 56) | (e[8] << 63)
            hi = rd64(x, 0)
        elif c == 9:
            lo = 0x40 | _join_rgb(e, 7) | 0xFFFE000000000000
            hi = rd64(x, 0)
        elif c == 5:
            lo = 0x20 | (e[0] << 6) | _join_rgb(e[1:], 8) | (e[7] << 50) | (e[8] << 58)
            hi = (e[8] >> 6) | (_unpad(rd32(x, 0)) << 2) | (_unpad(rd32(x, 4)) << 33)
        elif c == 10:
            lo = 0x20 | _join_rgb(e, 8) | 0x3FC000000000000 | (e[6] << 58)
            hi = (e[6] >> 6) | (_unpad(rd32(x, 0)) << 2)
        else:
            lo = rd64(e, 0)
            hi = rd64(x, 0)
        out[j * 16:j * 16 + 8] = (lo & M64).to_bytes(8, "little")
        out[j * 16 + 8:j * 16 + 16] = (hi & M64).to_bytes(8, "little")
    return bytes(out)


def _join_bc4(endpoints: bytes, indices: bytes, blocks: bytearray, stride: int, offset: int = 0) -> None:
    n = (len(blocks) - offset + stride - 8) // stride
    for i in range(n):
        s = indices[i * 6:i * 6 + 6]
        idx = int.from_bytes(s[0:2], "little") | (int.from_bytes(s[2:6], "little") << 16)
        v = int.from_bytes(endpoints[i * 2:i * 2 + 2], "little") | (idx << 16)
        o = offset + i * stride
        blocks[o:o + 8] = (v & M64).to_bytes(8, "little")


def fields_join(split: bytes, length: int, fmt: int) -> bytes:
    if len(split) != length:
        raise VanillaArtError(f"split payload is {len(split)} bytes; the chain needs {length}")
    blocks = bytearray(length)
    if fmt == BC1:
        n = length // 8
        hi = split[n * 4:]
        for i in range(n):
            blocks[i * 8:i * 8 + 4] = split[i * 4:i * 4 + 4]
            blocks[i * 8 + 4:i * 8 + 8] = hi[i * 4:i * 4 + 4]
    elif fmt == BC4:
        _join_bc4(split, split[length // 8 * 2:], blocks, 8)
    else:  # BC5: two BC4 halves
        n = length // 16
        _join_bc4(split, split[n * 2:], blocks, 16)
        _join_bc4(split[n * 8:], split[n * 10:], blocks, 16, offset=8)
    return bytes(blocks)


def join(raw: bytes, top_only: bool = False) -> bytes:
    """A `.dds.split` entry -> the plain DDS the game builds from it (DdsFile.TryJoin). top_only: the bytes after the
    top mip level are left out (BC7 only; the header still names the full chain)."""
    info = header(raw)
    if info["format"] not in SPLITTABLE:
        raise VanillaArtError(f"DXGI format {info['format']} never splits")
    length = chain_length(info)
    payload = raw[HEADER:]
    if info["format"] == BC7:
        top = level_length(info["width"], info["height"], BC7) // 16 if top_only else None
        blocks = bc7_join(payload, length // 16, top)
    else:
        blocks = fields_join(payload, length, info["format"])
    return raw[:HEADER] + blocks


# ─────────────────────────────────────────────────────── decode ──

def _bc4_decode(blocks: bytes, w: int, h: int):
    import numpy as np
    bw, bh = (w + 3) // 4, (h + 3) // 4
    a = np.frombuffer(blocks[: bw * bh * 8], dtype="<u8").astype(np.uint64)
    r0 = (a & np.uint64(0xFF)).astype(np.int32)
    r1 = ((a >> np.uint64(8)) & np.uint64(0xFF)).astype(np.int32)
    pal = np.zeros((a.size, 8), np.int32)
    pal[:, 0], pal[:, 1] = r0, r1
    big = r0 > r1
    for i in range(1, 7):     # r0 > r1: six interpolated values
        pal[:, i + 1] = np.where(big, ((7 - i) * r0 + i * r1) // 7, pal[:, i + 1])
    for i in range(1, 5):     # else: four interpolated values, then 0 and 255
        pal[:, i + 1] = np.where(big, pal[:, i + 1], ((5 - i) * r0 + i * r1) // 5)
    pal[:, 6] = np.where(big, pal[:, 6], 0)
    pal[:, 7] = np.where(big, pal[:, 7], 255)
    idx = np.stack([((a >> np.uint64(16 + 3 * k)) & np.uint64(7)).astype(np.int32) for k in range(16)], 1)
    px = np.take_along_axis(pal, idx, 1).astype(np.uint8).reshape(bh, bw, 4, 4)
    return px.transpose(0, 2, 1, 3).reshape(bh * 4, bw * 4)[:h, :w]


def _swizzle(rgba, packed: int):
    if packed == 0:
        return rgba
    src = rgba.copy()
    for ch in range(4):
        sel = (packed >> (8 * ch)) & 0xFF
        if sel == 0:
            continue                      # Identity
        if sel == 1:
            rgba[..., ch] = 0
        elif sel == 2:
            rgba[..., ch] = 255
        elif 3 <= sel <= 6:
            rgba[..., ch] = src[..., sel - 3]
        else:
            raise VanillaArtError(f"swizzle channel {sel} is not one the game writes")
    return rgba


def decode(dds: bytes):
    """A plain (joined) DDS -> its top mip level as an RGBA PIL image, swizzle applied, premultiplied alpha undone."""
    import numpy as np
    from PIL import Image
    info = header(dds)
    w, h, fmt = info["width"], info["height"], info["format"]
    top = dds[HEADER:HEADER + level_length(w, h, fmt)]
    if len(top) < level_length(w, h, fmt):
        raise VanillaArtError("DDS shorter than its top level")
    if fmt == BC4:
        r = _bc4_decode(top, w, h)
        rgba = np.zeros((h, w, 4), np.uint8)
        rgba[..., 0] = r
        rgba[..., 3] = 255
    elif fmt == RGBA32:
        rgba = np.frombuffer(top, np.uint8).reshape(h, w, 4).copy()
    elif fmt == R8:
        rgba = np.zeros((h, w, 4), np.uint8)
        rgba[..., 0] = np.frombuffer(top, np.uint8).reshape(h, w)
        rgba[..., 3] = 255
    elif fmt == RGBA64:
        rgba = (np.frombuffer(top, "<u2").reshape(h, w, 4) >> 8).astype(np.uint8)
    else:
        # BC1/BC5/BC7/DXT5: Pillow's BCn decoder reads the DX10 header and the top level.
        im = Image.open(io.BytesIO(dds[:HEADER] + top))
        im.load()
        rgba = np.array(im.convert("RGBA"))
        if fmt == BC5:  # two channels: Pillow fills R,G; B and A follow the DDS convention
            rgba[..., 2] = 0
            rgba[..., 3] = 255
    rgba = _swizzle(rgba, info["swizzle"])
    if info["alpha"] == 2:  # premultiplied: undo for a straight-alpha PNG
        a = rgba[..., 3:4].astype(np.float32)
        with np.errstate(divide="ignore", invalid="ignore"):
            rgb = np.where(a > 0, np.clip(rgba[..., :3] * 255.0 / a + 0.5, 0, 255), 0)
        rgba[..., :3] = rgb.astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def read_entry(zpath: Path, entry: str):
    try:
        raw = _zip(zpath).read(entry)
    except NotImplementedError as ex:   # zstd (zip method 93) needs Python 3.14's zipfile
        raise VanillaArtError(f"{zpath}: {ex} (Python {sys.version.split()[0]}; 1.7 packs need 3.14+)") from ex
    dds = join(raw, top_only=True) if entry.endswith(".split") else raw
    return decode(dds)


def image(texpath: str, game: Path | None = None):
    """The picture the game draws for this texPath. Raises VanillaArtError naming the packs searched."""
    hits = which(texpath, game)
    if not hits:
        pk = packs(game)
        if not pk:
            raise VanillaArtError(f"no 1.7 Assets.zip under {Path(game) if game else GAME}: could not look")
        raise VanillaArtError(f"{texpath}: in none of {', '.join(p[0] for p in pk)} "
                              f"({len(pk)} packs, {sum(len(_texnames(*p)) for p in pk)} textures)")
    _, zpath, entry = hits[-1]
    return read_entry(zpath, entry)


def png(texpath: str, out: Path | str, game: Path | None = None) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    image(texpath, game).save(out)
    return out


# ──────────────────────────────────── the extract cache (bundle_textures layout) ──
# Every tool that shows vanilla pictures reads one folder in the layout extract_bundle_textures.py made for 1.6:
# <root>/index.csv (sourceKey, m_Name, container, file, width, height) and <root>/<sourceKey>/... PNGs. extract()
# writes the 1.7 pictures in that layout, and bundle_root() is the one answer to "which folder".

LEGACY_BUNDLES = Path("/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures")   # the 1.6 extract (Archmagi)
SOURCE_KEY = {"Core": "ludeon.rimworld.core", "Royalty": "ludeon.rimworld.royalty",
              "Ideology": "ludeon.rimworld.ideology", "Biotech": "ludeon.rimworld.biotech",
              "Anomaly": "ludeon.rimworld.anomaly", "Odyssey": "ludeon.rimworld.odyssey"}
STAMP = "vanilla17.json"
_WARNED: set = set()


def cache17_root() -> Path:
    """RM_BUNDLE_TEXTURES, else <RimMandrake data root>/vanilla17/bundle_textures (rmpaths.py)."""
    env = os.environ.get("RM_BUNDLE_TEXTURES", "").strip()
    if env:
        return Path(env)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from rmpaths import rm_path
    return rm_path("vanilla17", "bundle_textures")


def game_version(game: Path | None = None) -> str:
    try:
        return ((Path(game) if game else GAME) / "Version.txt").read_text().strip()
    except OSError:
        return ""


def bundle_root(quiet: bool = False) -> Path:
    """The vanilla picture cache every tool reads. The 1.7 cache when it is built; else the 1.6 extract, with a
    warning on stderr when a 1.7 install is here (its pictures are then the 1.6 ones)."""
    try:
        c = cache17_root()
    except Exception as ex:  # noqa: BLE001 - no data root: say so, read the legacy folder
        c = None
        why = f"no data root ({ex})"
    if c is not None and (c / "index.csv").is_file():
        if not quiet and "stale" not in _WARNED:
            try:
                st = json.loads((c / STAMP).read_text())
            except (OSError, ValueError):
                st = {}
            gv = game_version()
            if gv and st.get("game_version") != gv:
                _WARNED.add("stale")
                print(f"vanilla_art: {c} holds the pictures of {st.get('game_version') or 'an unknown build'}; "
                      f"the install is {gv}. Rebuild: python3 src/RimMandrake/Utils/art/vanilla_art.py extract",
                      file=sys.stderr)
        return c
    if c is not None:
        why = f"{c / 'index.csv'} absent"
    if not quiet and packs() and "absent" not in _WARNED:
        _WARNED.add("absent")
        print(f"vanilla_art: the install is RimWorld {game_version() or '1.7'} but its picture cache is not built "
              f"({why}); tools show the 1.6 pictures of {LEGACY_BUNDLES}. Build it: "
              f"python3 src/RimMandrake/Utils/art/vanilla_art.py extract", file=sys.stderr)
    return LEGACY_BUNDLES


# A folder rename on a Windows drive can fail while Windows still holds a file of the new tree (Archmagi 2026-12-05:
# PermissionError once, the same rename passed seconds later). The deadline guards a lock that never clears (a hang);
# it is over 10 times the one lock measured (under 10 s).
RENAME_DEADLINE = 120.0
RENAME_WAIT = 2.0


def _rename(src: Path, dst: Path) -> None:
    t0 = time.time()
    while True:
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if time.time() - t0 > RENAME_DEADLINE:
                raise
            time.sleep(RENAME_WAIT)


def extract(out: Path | None = None, game: Path | None = None, legacy: Path | None = LEGACY_BUNDLES,
            log=print) -> dict:
    """Decode every texture of every pack into `out` in the bundle_textures layout. The non-Ludeon folders and rows
    of the legacy 1.6 extract (mod AssetBundles) are copied beside them when that folder exists. Returns counts."""
    out = Path(out) if out else cache17_root()
    if not packs(game):
        raise VanillaArtError(f"no Assets.zip under {Path(game) if game else GAME}: could not look")
    tmp = out.with_name(out.name + ".building")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    rows, failed, t0 = [], [], time.time()
    counts = {}
    for label, zpath, prefix in packs(game):
        key = SOURCE_KEY.get(label, "ludeon.rimworld." + label.lower())
        n = 0
        for low, entry in sorted(_texnames(label, zpath, prefix).items()):
            stem = entry[len(prefix):]
            for suf in ("-premul.dds.split", ".dds.split", "-premul.dds", ".dds"):
                if stem.endswith(suf):
                    stem = stem[: -len(suf)]
                    break
            base, dot, ext = stem.rpartition(".")
            texpath = base if dot and ext.lower() in SOURCE_EXTS else stem
            rel = f"{key}/textures/{texpath}.png"
            try:
                im = read_entry(zpath, entry)
                dest = tmp / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                im.save(dest, format="PNG")
            except Exception as ex:  # noqa: BLE001 - every failure is named in the result
                failed.append(f"{label}:{entry}: {ex}")
                continue
            rows.append({"sourceKey": key, "m_Name": texpath.rsplit("/", 1)[-1],
                         "container": f"assets/data/{key}/textures/{texpath.lower()}.png", "file": rel,
                         "width": im.size[0], "height": im.size[1]})
            n += 1
        counts[label] = n
        log(f"  {label}: {n} pictures ({time.time() - t0:.0f} s)")
    carried = 0
    if legacy and Path(legacy, "index.csv").is_file():
        legacy = Path(legacy)
        keep = set()
        with open(legacy / "index.csv", newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["sourceKey"].lower().startswith("ludeon."):
                    continue
                rows.append({k: r.get(k, "") for k in ("sourceKey", "m_Name", "container", "file", "width", "height")})
                keep.add(r["file"].split("/", 1)[0])
                carried += 1
        for d in sorted(p for p in legacy.iterdir() if p.is_dir() and not p.name.lower().startswith("ludeon.")):
            shutil.copytree(d, tmp / d.name, dirs_exist_ok=True)
        log(f"  carried {carried} mod AssetBundle rows from {legacy}")
    with open(tmp / "index.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["sourceKey", "m_Name", "container", "file", "width", "height"])
        w.writeheader()
        w.writerows(rows)
    stamp = {"game_version": game_version(game), "built": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "packs": counts, "failed": failed, "carried_mod_rows": carried,
             "legacy": str(legacy) if legacy and Path(legacy, "index.csv").is_file() else None,
             "out": str(out)}
    if failed:
        shutil.rmtree(tmp)
        return stamp
    (tmp / STAMP).write_text(json.dumps(stamp, indent=1))
    if out.exists():
        old = out.with_name(out.name + ".old")
        if old.exists():
            shutil.rmtree(old)
        _rename(out, old)
        _rename(tmp, out)
        shutil.rmtree(old)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        _rename(tmp, out)
    return stamp


def cached(name_or_texpath: str, root: Path | None = None) -> Path | None:
    """The cached PNG of a Ludeon picture by texPath (`Things/Pawn/Humanlike/Hairs/Mop_south`) or bare name
    (`Mop_south`, the last pack that has it), in the cache bundle_root() names; None when absent."""
    root = Path(root) if root else bundle_root()
    want = name_or_texpath.replace("\\", "/").strip("/").lower()
    by_path, by_name = _ludeon_rows(root)
    hit = by_path.get(want) if "/" in want else by_name.get(want)
    return hit if hit and hit.is_file() else None


_ROWS: dict = {}


def _ludeon_rows(root: Path) -> tuple[dict, dict]:
    """({texPath lower: file}, {m_Name lower: file}) of the Ludeon rows of one cache; the last row wins."""
    idx = root / "index.csv"
    try:
        key = (str(idx), idx.stat().st_mtime_ns)
    except OSError:
        return {}, {}
    if key not in _ROWS:
        by_path, by_name = {}, {}
        with open(idx, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if not r["sourceKey"].lower().startswith("ludeon."):
                    continue
                f = root / r["file"]
                cont = (r.get("container") or "").lower()
                if cont:
                    by_path[cont.split("/textures/", 1)[-1].rsplit(".", 1)[0]] = f
                by_name[r["m_Name"].lower()] = f
        _ROWS[key] = (by_path, by_name)
    return _ROWS[key]


# ─────────────────────────────────────────────────────────── CLI ──

def census(game: Path | None = None, decode_all: bool = False) -> dict:
    """Join (and with decode_all, decode) every texture entry of every pack. Counts per pack; failures named."""
    out = {}
    for label, path, prefix in packs(game):
        ok, bad = 0, []
        for entry in _texnames(label, path, prefix).values():
            try:
                raw = _zip(path).read(entry)
                dds = join(raw, top_only=decode_all) if entry.endswith(".split") else raw
                if decode_all:
                    decode(dds)
                else:
                    header(dds)
                ok += 1
            except Exception as ex:  # noqa: BLE001 - a census names every failure
                bad.append(f"{entry}: {ex}")
        out[label] = {"ok": ok, "failed": bad}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("png"); p.add_argument("texpath"); p.add_argument("-o", "--out")
    p = sub.add_parser("which"); p.add_argument("texpath")
    p = sub.add_parser("ls"); p.add_argument("prefix")
    p = sub.add_parser("census"); p.add_argument("--decode", action="store_true")
    p = sub.add_parser("extract", help="decode every pack into the picture cache (bundle_textures layout)")
    p.add_argument("--out", help="default: cache17_root()")
    p.add_argument("--no-legacy", action="store_true", help="do not carry the 1.6 extract's mod AssetBundle rows")
    sub.add_parser("root", help="the cache folder that tools read now")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "png":
            out = Path(a.out) if a.out else Path(a.texpath.replace("/", "_") + ".png")
            png(a.texpath, out)
            from PIL import Image
            im = Image.open(out)
            print(f"{out}  {im.size[0]}x{im.size[1]}  from {which(a.texpath)[-1][0]}")
        elif a.cmd == "which":
            hits = which(a.texpath)
            if not hits:
                print(f"{a.texpath}: in no pack (searched {', '.join(p[0] for p in packs()) or 'nothing: no Assets.zip'})")
                return 1
            for label, path, entry in hits:
                print(f"{label}\t{path}\t{entry}")
        elif a.cmd == "ls":
            rows = ls(a.prefix)
            for label, tp in rows:
                print(f"{label}\t{tp}")
            print(f"{len(rows)} textures", file=sys.stderr)
        elif a.cmd == "census":
            res = census(decode_all=a.decode)
            if not res:
                print(f"COULD NOT LOOK: no Assets.zip under {GAME}")
                return 2
            for label, r in res.items():
                print(f"{label}: {r['ok']} ok, {len(r['failed'])} failed")
                for f in r["failed"][:20]:
                    print("   ", f)
            return 1 if any(r["failed"] for r in res.values()) else 0
        elif a.cmd == "extract":
            st = extract(Path(a.out) if a.out else None, legacy=None if a.no_legacy else LEGACY_BUNDLES)
            print(f"{st['out']}: RimWorld {st['game_version']}, {sum(st['packs'].values())} pictures "
                  f"({', '.join(f'{k} {v}' for k, v in st['packs'].items())}), {st['carried_mod_rows']} mod rows "
                  f"carried, {len(st['failed'])} failed")
            for f in st["failed"][:20]:
                print("   ", f)
            return 1 if st["failed"] else 0
        elif a.cmd == "root":
            print(bundle_root())
    except VanillaArtError as ex:
        print(f"vanilla_art: {ex}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
