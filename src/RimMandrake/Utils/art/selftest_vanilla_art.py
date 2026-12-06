#!/usr/bin/env python3
"""selftest_vanilla_art.py — the 1.7 picture reader (vanilla_art.py) rebuilds and decodes what the game bakes.

Offline: no install needed. The forward direction (the game's AssetBake split, Waylith.dll
Bc7StreamSplit.Split and DdsFile.SplitFields) is transcribed here, apart from the module, from the decompiled
source; the module's join must invert it bit for bit for every BC7 command class and for BC1/BC4/BC5.
Then a fake install (a zip in the 1.7 layout) goes through which/image/extract/cached/bundle_root.

Promises (design/specs/2026-12-05-vanilla-art-reader/boundary.md):
  join_inverts_split_bc7, join_inverts_split_fields, join_refuses_a_wrong_length, bc4_decodes_known_block,
  swizzle_grey_and_premul, which_prefers_split_and_last_pack, extract_writes_bundle_layout, bundle_root_prefers_built_cache
"""
from __future__ import annotations

import csv
import io
import os
import random
import struct
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vanilla_art as V  # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


# ───────────── the game's forward split, transcribed from Waylith.dll (independent of the module) ──

ORDER = (9, 6, 10, 5, 1, 3, 4, 0, 2, 7, 8)
EP = (8, 8, 8, 8, 8, 9, 9, 8, 8, 6, 7)
IX = (8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 4)


def _tzc(v: int) -> int:
    return (v & -v).bit_length() - 1 if v else 64


def g_command(lo: int, hi: int) -> int:
    if lo & 0xFF == 0:
        return 8
    n = _tzc(lo)
    if n == 6 and lo >> 49 == 32767:
        return 9
    if n == 5 and (lo >> 6) & 3 == 0 and (lo >> 50) & 0xFF == 255 and hi >> 33 == 0:
        return 10
    return n


def g_split_rgb(lo: int, pos: int) -> list:
    v = lo >> pos
    c = [(v >> (7 * i)) & 0x7F for i in range(6)]
    return [(c[0] - c[2]) & 0x7F, (c[1] - c[3]) & 0x7F, c[2], (c[3] - c[2]) & 0x7F, (c[4] - c[2]) & 0x7F,
            (c[5] - c[3]) & 0x7F]


def g_pad(x: int) -> int:
    return ((x & 1) | ((x & 0xFFFFFFFE) << 1)) & 0xFFFFFFFF


def g_records(c: int, lo: int, hi: int) -> tuple[bytes, bytes]:
    if c == 6:
        e = g_split_rgb(lo, 7) + [(lo >> 49) & 0x7F, (lo >> 56) & 0x7F, lo >> 63]
        return bytes(e), hi.to_bytes(8, "little")
    if c == 9:
        return bytes(g_split_rgb(lo, 7)), hi.to_bytes(8, "little")
    if c == 5:
        e = [(lo >> 6) & 3] + g_split_rgb(lo, 8) + [(lo >> 50) & 0xFF, ((lo >> 58) | (hi << 6)) & 0xFF]
        x = g_pad((hi >> 2) & 0x7FFFFFFF).to_bytes(4, "little") + g_pad((hi >> 33) & 0xFFFFFFFF).to_bytes(4, "little")
        return bytes(e), x
    if c == 10:
        e = g_split_rgb(lo, 8) + [((lo >> 58) | (hi << 6)) & 0xFF]
        return bytes(e), g_pad((hi >> 2) & 0x7FFFFFFF).to_bytes(4, "little")
    return lo.to_bytes(8, "little"), hi.to_bytes(8, "little")


def g_split_bc7(blocks: bytes) -> bytes:
    n = len(blocks) // 16
    los = [int.from_bytes(blocks[i * 16:i * 16 + 8], "little") for i in range(n)]
    his = [int.from_bytes(blocks[i * 16 + 8:i * 16 + 16], "little") for i in range(n)]
    cmds = [g_command(los[i], his[i]) for i in range(n)]
    eps = {c: bytearray() for c in range(11)}
    ixs = {c: bytearray() for c in range(11)}
    for i in range(n):
        e, x = g_records(cmds[i], los[i], his[i])
        eps[cmds[i]] += e
        ixs[cmds[i]] += x
    return bytes(cmds) + b"".join(bytes(eps[c]) for c in ORDER) + b"".join(bytes(ixs[c]) for c in ORDER)


def g_split_fields(blocks: bytes, fields: tuple) -> bytes:
    stride = sum(fields)
    n = len(blocks) // stride
    out, off = bytearray(), 0
    for f in fields:
        for k in range(n):
            out += blocks[k * stride + off:k * stride + off + f]
        off += f
    return bytes(out)


def dds_header(w: int, h: int, mips: int, fmt: int, alpha: int = 1, swizzle: int = 0) -> bytes:
    b = bytearray(148)
    struct.pack_into("<IIIii", b, 0, V.DDS_MAGIC, 124, 659463, h, w)
    struct.pack_into("<i", b, 28, mips)
    struct.pack_into("<i", b, 32, swizzle)
    struct.pack_into("<III", b, 76, 32, 4, V.DX10)
    struct.pack_into("<I", b, 108, 4198408)
    struct.pack_into("<III", b, 128, fmt, 3, 0)
    struct.pack_into("<II", b, 140, 1, alpha)
    return bytes(b)


def bc7_blocks(rng: random.Random, n: int) -> bytes:
    """Random BC7 blocks that hit every one of the 11 command classes."""
    out = bytearray()
    for i in range(n):
        kind = i % 11
        lo, hi = rng.getrandbits(64), rng.getrandbits(64)
        if kind == 8:
            lo &= ~0xFF
        elif kind == 9:      # mode 6, alpha endpoints all ones
            lo = (lo & ~0x7F) | 0x40
            lo = (lo & ((1 << 49) - 1)) | (32767 << 49)
        elif kind == 10:     # mode 5, rotation 0, alpha endpoints 255, high alpha indices zero
            lo = (lo & ~0x3F) | 0x20
            lo &= ~(3 << 6)
            lo = (lo & ~(0xFF << 50)) | (0xFF << 50)
            hi &= (1 << 33) - 1
        else:                # mode `kind`: bit `kind` set, lower bits clear
            lo = (lo & ~((1 << (kind + 1)) - 1)) | (1 << kind)
            if kind == 6 and lo >> 49 == 32767:
                lo ^= 1 << 50
            if kind == 5 and (lo >> 6) & 3 == 0 and (lo >> 50) & 0xFF == 255 and hi >> 33 == 0:
                hi |= 1 << 40
        out += (lo & V.M64).to_bytes(8, "little") + (hi & V.M64).to_bytes(8, "little")
    return bytes(out)


# ───────────────────────────────────────────────────────────── tests ──

def t_join_inverts_split_bc7() -> None:
    rng = random.Random(1707)
    w = h = 16                          # 16 blocks at mip 0, 4 + 1 + 1 + 1 down the chain = 23 blocks
    info = {"width": w, "height": h, "mips": 5, "format": V.BC7}
    blocks = bc7_blocks(rng, V.chain_length(info) // 16)
    cmds = {g_command(int.from_bytes(blocks[i:i + 8], "little"), int.from_bytes(blocks[i + 8:i + 16], "little"))
            for i in range(0, len(blocks), 16)}
    check("bc7 fixture covers all 11 commands", cmds == set(range(11)), f"{sorted(cmds)}")
    raw = dds_header(w, h, 5, V.BC7) + g_split_bc7(blocks)
    joined = V.join(raw)
    check("join_inverts_split_bc7", joined[148:] == blocks,
          f"{sum(a != b for a, b in zip(joined[148:], blocks))} bytes differ")
    top = V.join(raw, top_only=True)
    check("join top_only rebuilds the top level", top[148:] == blocks[:16 * 16])


def t_join_inverts_split_fields() -> None:
    rng = random.Random(42)
    for fmt, fields, bb in ((V.BC1, (4, 4), 8), (V.BC4, (2, 6), 8), (V.BC5, (2, 6, 2, 6), 16)):
        info = {"width": 32, "height": 32, "mips": 6, "format": fmt}
        n = V.chain_length(info)
        blocks = bytes(rng.getrandbits(8) for _ in range(n))
        raw = dds_header(32, 32, 6, fmt) + g_split_fields(blocks, fields)
        check(f"join_inverts_split_fields dxgi {fmt}", V.join(raw)[148:] == blocks)


def t_join_refuses_a_wrong_length() -> None:
    fixtures = [(V.BC7, g_split_bc7(bc7_blocks(random.Random(3), 16)))]
    for fmt, fields in ((V.BC1, (4, 4)), (V.BC4, (2, 6)), (V.BC5, (2, 6, 2, 6))):
        fixtures.append((fmt, g_split_fields(bytes(16 * sum(fields)), fields)))
    for fmt, payload in fixtures:
        raw = dds_header(16, 16, 1, fmt) + payload
        for bad, why in ((raw[:-1], "one byte short"), (raw + b"\0", "one byte long")):
            name = f"join_refuses_a_wrong_length (DXGI {fmt}, {why})"
            try:
                V.join(bad)
                check(name, False, "joined without complaint")
            except V.VanillaArtError:
                check(name, True)


def t_bc4_decodes_known_block() -> None:
    # r0=200 > r1=100: index 0 -> 200, 1 -> 100, 2 -> (6*200+1*100)//7 = 185; indices 0,1,2,0,... in raster order
    idx = [0, 1, 2, 0] * 4
    bits = sum(v << (3 * k) for k, v in enumerate(idx))
    block = bytes([200, 100]) + bits.to_bytes(6, "little")
    px = V._bc4_decode(block, 4, 4)
    want = [[200, 100, 185, 200]] * 4
    check("bc4_decodes_known_block", px.tolist() == want, f"{px.tolist()}")
    # r0 <= r1: index 2 is (4*50 + 150)//5 = 70, and indices 6 and 7 are 0 and 255.
    idx = [6, 7, 2, 7] * 4
    bits = sum(v << (3 * k) for k, v in enumerate(idx))
    block2 = bytes([50, 150]) + bits.to_bytes(6, "little")
    row = V._bc4_decode(block2, 4, 4)[0].tolist()
    check("bc4 low-mode interpolation and extremes", row == [0, 255, 70, 255], f"lane values {row}")


def t_swizzle_grey_and_premul() -> None:
    grey = 0x02030303                    # R=Red, G=Red, B=Red, A=One: what the game writes for a grey BC4 texture
    block = bytes([90, 90]) + bytes(6)
    im = V.decode(dds_header(4, 4, 1, V.BC4, alpha=3, swizzle=grey) + block)
    check("swizzle grey: BC4 reads as grey, opaque", im.getpixel((1, 1)) == (90, 90, 90, 255), f"{im.getpixel((1, 1))}")
    rgba = bytes([50, 25, 0, 128] * 16)  # premultiplied (100, 50, 0) at alpha 128
    im = V.decode(dds_header(4, 4, 1, V.RGBA32, alpha=2) + rgba)
    p = im.getpixel((0, 0))
    check("premultiplied alpha undone", abs(p[0] - 100) <= 1 and abs(p[1] - 50) <= 1 and p[3] == 128, f"{p}")
    im = V.decode(dds_header(4, 4, 1, V.RGBA32, alpha=1) + rgba)
    check("straight alpha left alone", im.getpixel((0, 0)) == (50, 25, 0, 128))


def _fake_install(root: Path) -> Path:
    """An install in the 1.7 layout: Core and one DLC, a split and a plain entry, one texPath in both packs."""
    game = root / "RimWorld"
    (game / "Data" / "Royalty").mkdir(parents=True)
    (game / "Version.txt").write_text("1.7.9999 test")
    red = dds_header(4, 4, 1, V.RGBA32) + bytes([255, 0, 0, 255] * 16)
    blue = dds_header(4, 4, 1, V.RGBA32) + bytes([0, 0, 255, 255] * 16)
    bc7 = bc7_blocks(random.Random(9), 1)
    with zipfile.ZipFile(game / "Assets.zip", "w") as z:
        z.writestr("Resources/Textures/Things/Item/Thing_a.png.dds", red)
        z.writestr("Resources/Textures/Things/Item/Thing_a.png.dds.split", dds_header(4, 4, 1, V.BC7) + g_split_bc7(bc7))
        z.writestr("Resources/Textures/Things/Both.psd.dds", red)
        z.writestr("Resources/Sounds/x.ogg", b"OggS")
    with zipfile.ZipFile(game / "Data" / "Royalty" / "Assets.zip", "w") as z:
        z.writestr("Textures/Things/Both.psd.dds", blue)
    return game


def t_which_prefers_split_and_last_pack(game: Path) -> None:
    h = V.which("Things/Item/Thing_a", game)
    check("which: .dds.split wins over .dds", len(h) == 1 and h[0][2].endswith(".png.dds.split"), f"{h}")
    h = V.which("Things/Both", game)
    check("which: a DLC copy is the last hit", [x[0] for x in h] == ["Core", "Royalty"], f"{h}")
    check("image: the last pack's picture", V.image("Things/Both", game).getpixel((0, 0)) == (0, 0, 255, 255))
    check("which: texPath with an extension", len(V.which("Things/Both.png", game)) == 2)
    try:
        V.image("Things/Nope", game)
        check("image: a missing texPath raises, naming the packs", False, "no exception")
    except V.VanillaArtError as ex:
        check("image: a missing texPath raises, naming the packs", "Core" in str(ex) and "Royalty" in str(ex), str(ex))


def t_extract_writes_bundle_layout(game: Path, tmp: Path) -> None:
    legacy = tmp / "legacy"
    (legacy / "some.mod" / "textures").mkdir(parents=True)
    (legacy / "some.mod" / "textures" / "x.png").write_bytes(b"png")
    (legacy / "ludeon.rimworld.core").mkdir()
    with open(legacy / "index.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sourceKey", "m_Name", "container", "file", "width", "height"])
        w.writerow(["ludeon.rimworld.core", "Old", "", "ludeon.rimworld.core/Old.png", 4, 4])
        w.writerow(["some.mod", "x", "assets/data/some.mod/textures/x.png", "some.mod/textures/x.png", 4, 4])
    out = tmp / "cache" / "bundle_textures"
    st = V.extract(out, game=game, legacy=legacy, log=lambda *_: None)
    check("extract: no failures", st["failed"] == [], f"{st['failed']}")
    rows = list(csv.DictReader(open(out / "index.csv", newline="")))
    keys = {(r["sourceKey"], r["m_Name"]) for r in rows}
    check("extract: Core and DLC rows, 1.6 Ludeon rows dropped, mod rows carried",
          keys == {("ludeon.rimworld.core", "Thing_a"), ("ludeon.rimworld.core", "Both"),
                   ("ludeon.rimworld.royalty", "Both"), ("some.mod", "x")}, f"{sorted(keys)}")
    r = next(r for r in rows if r["m_Name"] == "Thing_a")
    check("extract: container in the bundle form",
          r["container"] == "assets/data/ludeon.rimworld.core/textures/things/item/thing_a.png", r["container"])
    check("extract: every row's file exists", all((out / r["file"]).is_file() for r in rows))
    check("extract: stamp names the build", '"1.7.9999 test"' in (out / V.STAMP).read_text())
    c = V.cached("Thing_a", out)
    check("cached: by bare name", c is not None and c.name == "Thing_a.png", f"{c}")
    c = V.cached("Things/Both", out)
    check("cached: by texPath, the DLC copy last", c is not None and "royalty" in str(c), f"{c}")
    st2 = V.extract(out, game=game, legacy=None, log=lambda *_: None)
    check("extract: a rebuild replaces the cache", not (out.parent / "bundle_textures.old").exists()
          and not any(r["sourceKey"] == "some.mod" for r in csv.DictReader(open(out / "index.csv", newline="")))
          and st2["carried_mod_rows"] == 0)


def t_failed_extract_keeps_existing_cache(game: Path, tmp: Path) -> None:
    out = tmp / "cache" / "bundle_textures"
    index = (out / "index.csv").read_bytes()
    stamp = (out / V.STAMP).read_bytes()
    picture = V.cached("Thing_a", out)
    pixels = picture.read_bytes()
    # Simulate a zipfile version that cannot read the game's compression method.
    with patch.object(zipfile.ZipFile, "read", side_effect=NotImplementedError("zip method 93")):
        result = V.extract(out, game=game, legacy=None, log=lambda *_: None)
    check("failed extract: reports every unreadable texture and Python version",
          len(result["failed"]) == 3 and all(f"Python {sys.version.split()[0]}" in f for f in result["failed"]))
    check("failed extract: keeps the existing index, stamp and PNG",
          (out / "index.csv").read_bytes() == index and (out / V.STAMP).read_bytes() == stamp
          and picture.is_file() and picture.read_bytes() == pixels)


def t_extract_survives_a_transient_rename_lock(game: Path, tmp: Path) -> None:
    """Archmagi 2026-12-05: the final rename of the built cache on a Windows drive raised PermissionError once; the
    same rename passed seconds later."""
    real, calls = os.replace, {"n": 0}

    def flaky(a, b):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise PermissionError(13, "Permission denied", str(a))
        return real(a, b)

    out = tmp / "flaky" / "bundle_textures"
    V.os.replace = flaky
    V.RENAME_WAIT = 0.0
    try:
        st = V.extract(out, game=game, legacy=None, log=lambda *_: None)
        check("extract_survives_a_transient_rename_lock", (out / "index.csv").is_file() and st["failed"] == [],
              f"calls {calls['n']}")
    except PermissionError as ex:
        check("extract_survives_a_transient_rename_lock", False, f"raised {ex}")
    finally:
        V.os.replace = real


def t_bundle_root_prefers_built_cache(tmp: Path) -> None:
    old = os.environ.get("RM_BUNDLE_TEXTURES")
    try:
        os.environ["RM_BUNDLE_TEXTURES"] = str(tmp / "cache" / "bundle_textures")
        check("bundle_root: the built cache", V.bundle_root(quiet=True) == tmp / "cache" / "bundle_textures")
        os.environ["RM_BUNDLE_TEXTURES"] = str(tmp / "nowhere")
        check("bundle_root: no cache -> the 1.6 extract", V.bundle_root(quiet=True) == V.LEGACY_BUNDLES)
    finally:
        if old is None:
            os.environ.pop("RM_BUNDLE_TEXTURES", None)
        else:
            os.environ["RM_BUNDLE_TEXTURES"] = old


def main() -> int:
    t_join_inverts_split_bc7()
    t_join_inverts_split_fields()
    t_join_refuses_a_wrong_length()
    t_bc4_decodes_known_block()
    t_swizzle_grey_and_premul()
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        V._ZIPS.clear()
        V._NAMES.clear()
        game = _fake_install(tmp)
        t_which_prefers_split_and_last_pack(game)
        t_extract_writes_bundle_layout(game, tmp)
        t_failed_extract_keeps_existing_cache(game, tmp)
        t_extract_survives_a_transient_rename_lock(game, tmp)
        t_bundle_root_prefers_built_cache(tmp)
        for z in V._ZIPS.values():
            z.close()
        V._ZIPS.clear()
        V._NAMES.clear()
    print(f"{'FAIL' if FAILS else 'PASS'}: selftest_vanilla_art ({len(FAILS)} failed)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
