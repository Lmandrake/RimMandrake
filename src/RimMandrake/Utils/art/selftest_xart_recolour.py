#!/usr/bin/env python3
"""selftest_xart_recolour.py - a colour variant made by program keeps the adult's form and takes the variant's colour.

Reads src/RimMandrake/Utils/art/xart_recolour.py and the recolour step of src/RimMandrake/Utils/art/xart_drive.py
(recoloured_images, look_status) on hand-made pictures; no repo art, no artpipe queue.

The need (item EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN): a commissioned colour variant whose drawn views drift in anatomy
or coat between views. The made variant must:
  - keep each adult view's alpha (silhouette, scale) exactly;
  - carry the drawn variant's body colour onto the south and north views the variant never drew right;
  - keep the adult's thin dark linework (ink), and still move a dark BODY;
  - refuse a variant drawn in another form (NoAlign) and a result that reads as the adult (TooClose).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xart_recolour as R  # noqa: E402

FAILS = []


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{str(detail)[:300]}]"))
    if not cond:
        FAILS.append(msg)


def animal(w, h, body, eye=(240, 240, 240), ink=(10, 10, 10), size=96) -> np.ndarray:
    """An ellipse body of w x h with a 1 px ink outline, an ink stripe and a white eye."""
    yy, xx = np.mgrid[:size, :size]
    cy, cx = size / 2, size / 2
    r = ((yy - cy) / (h / 2)) ** 2 + ((xx - cx) / (w / 2)) ** 2
    a = np.zeros((size, size, 4), np.uint8)
    a[r <= 1.0] = (*ink, 255)
    a[r <= 0.85] = (*body, 255)
    a[(np.abs(xx - cx) <= 0) & (r <= 0.85)] = (*ink, 255)        # a 1 px inner ink line
    a[(np.abs(yy - cy + h / 6) <= 2) & (np.abs(xx - cx - w / 4) <= 2)] = (*eye, 255)
    return a


def save(td: Path, name: str, a: np.ndarray) -> str:
    p = td / f"{name}.png"
    Image.fromarray(a).save(p)
    return str(p)


def body_mean(a: np.ndarray, w, h, size=96) -> np.ndarray:
    yy, xx = np.mgrid[:size, :size]
    r = ((yy - size / 2) / (h / 2)) ** 2 + ((xx - size / 2) / (w / 2)) ** 2
    m = (r <= 0.6) & (np.abs(xx - size / 2) > 2) & (a[..., 3] > 0)
    return a[..., :3][m].mean(0)


def adult_set(td, body):
    shapes = {"east": (80, 40), "south": (44, 50), "north": (40, 56)}
    return {f: save(td, f"adult_{f}", animal(*shapes[f], body)) for f in R.FACINGS}, shapes


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        red, blue = (190, 60, 50), (50, 80, 200)
        adult, shapes = adult_set(td, red)
        var_east = save(td, "var_east", animal(*shapes["east"], blue))
        out, ov = R.recolour(adult, var_east)
        check(ov > 0.95, "an aligned reskin reads a high overlap", ov)
        for f in R.FACINGS:
            a = np.asarray(Image.open(adult[f]).convert("RGBA"))
            check((out[f][..., 3] == a[..., 3]).all(), f"{f}: the adult's alpha is kept exactly")
        for f in ("south", "north"):
            a = np.asarray(Image.open(adult[f]).convert("RGBA"))
            m = body_mean(out[f], *shapes[f])
            check(m[2] > m[0] + 60, f"{f}: the body takes the variant's blue", m)
            ink = (a[..., 3] > 0) & (a[..., :3].sum(-1) < 60)
            check(np.abs(out[f][ink][:, :3].astype(int) - a[ink][:, :3].astype(int)).max() <= 2,
                  f"{f}: the adult's ink (outline, 1 px inner line) keeps its colour")

        # a variant drawn without ink: the adult's ink is not painted over (Shulla)
        noink = animal(*shapes["east"], blue, ink=blue)
        out2, _ = R.recolour(adult, save(td, "var_noink", noink))
        a = np.asarray(Image.open(adult["south"]).convert("RGBA"))
        ink = (a[..., 3] > 0) & (a[..., :3].sum(-1) < 60)
        check(out2["south"][ink][:, :3].astype(int).sum(-1).max() < 60,
              "a variant drawn without ink leaves the adult's linework dark")

        # a dark body moves: it is not ink (Aveluthia)
        dd = td / "dark"
        dd.mkdir()
        dark_adult, _ = adult_set(dd, (30, 28, 32))
        brown = (140, 80, 40)
        try:
            out3, _ = R.recolour(dark_adult, save(dd, "var_brown", animal(*shapes["east"], brown)))
            m = body_mean(out3["north"], *shapes["north"])
            check(m[0] > 90 and m[0] > m[2] + 40, "a dark body takes the variant's colour (not kept as ink)", m)
            # a dark body's outline joins the body's dark mass (it is not thin ink), so it may move; it stays darker
            a = np.asarray(Image.open(dark_adult["north"]).convert("RGBA"))
            ink = (a[..., 3] > 0) & (a[..., :3].sum(-1) < 40)
            lit = out3["north"][ink][:, :3].astype(int).sum(-1).mean()
            check(lit < m.sum() - 100, "a dark body's outline stays visibly darker than the moved body", (lit, m.sum()))
        except R.Refused as e:
            check(False, "a dark body takes the variant's colour (not kept as ink)", e)

        # a thick dark spot and thin ink lines of one colour: the spot takes the variant's red, the lines stay ink.
        # The spot gives the dark cluster a shift; only the apply-stage ink guard keeps the lines (mutation-checked).
        sd = td / "spot"
        sd.mkdir()

        def spotted(w, h, body, spot):
            a = animal(w, h, body)
            a[44:56, 40:52] = (*spot, 255)
            return a
        sp_adult = {f: save(sd, f"adult_{f}", spotted(*shapes[f], red, (10, 10, 10))) for f in R.FACINGS}
        try:
            out4, _ = R.recolour(sp_adult, save(sd, "var", spotted(*shapes["east"], blue, (200, 30, 30))))
            spot = out4["south"][46:54, 42:50, :3].reshape(-1, 3).mean(0)
            check(spot[0] > 80 and spot[0] > spot[2] + 30, "a thick dark spot takes the variant's colour", spot)
            a = np.asarray(Image.open(sp_adult["south"]).convert("RGBA"))
            thin = (a[..., 3] > 0) & (a[..., :3].sum(-1) < 60)
            thin[40:60, 36:56] = False
            check(out4["south"][thin][:, :3].astype(int).sum(-1).max() < 60,
                  "thin ink of the spot's colour stays ink", out4["south"][thin][:, :3].astype(int).sum(-1).max())
        except R.Refused as e:
            check(False, "a thick dark spot takes the variant's colour", e)

        # refusals
        # another form: two small creatures at opposite corners where the adult is one body (Sipper's swarm and single,
        # inverted). A lone round blob is no test: the box fit stretches it onto the adult's ellipse.
        other = np.zeros_like(animal(30, 30, blue))
        blob = animal(20, 20, blue, size=24)
        other[8:32, 8:32] = blob
        other[64:88, 64:88] = blob
        try:
            R.recolour(adult, save(td, "var_other", other))
            check(False, "a variant drawn in another form is refused (NoAlign)")
        except R.NoAlign:
            check(True, "a variant drawn in another form is refused (NoAlign)")
        except R.Refused as e:
            check(False, "a variant drawn in another form is refused (NoAlign)", e)
        try:
            R.recolour(adult, save(td, "var_same", animal(*shapes["east"], (192, 62, 52))))
            check(False, "a variant in the adult's own colours is refused (TooClose)")
        except R.TooClose:
            check(True, "a variant in the adult's own colours is refused (TooClose)")

        # recolour_any: the program's fallbacks when no colour map can be read (2026-12-08, the 16 refused variants)
        try:
            out5, info = R.recolour_any(adult, save(td, "var_other2", other))
            check(info["method"] == "palette", "another form: the drawn variant's palette by luminance rank", info)
            for f in R.FACINGS:
                a = np.asarray(Image.open(adult[f]).convert("RGBA"))
                check((out5[f][..., 3] == a[..., 3]).all(), f"palette {f}: the adult's alpha is kept exactly")
            m = body_mean(out5["south"], *shapes["south"])
            check(m[2] > m[0] + 60, "palette: the south body takes the drawn variant's blue", m)
            a = np.asarray(Image.open(adult["south"]).convert("RGBA"))
            ink = (a[..., 3] > 0) & (a[..., :3].sum(-1) < 60)
            check(np.abs(out5["south"][ink][:, :3].astype(int) - a[ink][:, :3].astype(int)).max() <= 2,
                  "palette: the adult's ink keeps its colour")
        except R.Refused as e:
            check(False, "another form: the drawn variant's palette by luminance rank", e)
        try:
            out6, info = R.recolour_any(adult, save(td, "var_same2", animal(*shapes["east"], (192, 62, 52))))
            check(info["method"] == "morph", "a pattern-only variant: a colour morph of the adult", info)
            a = np.asarray(Image.open(adult["north"]).convert("RGBA"))
            check((out6["north"][..., 3] == a[..., 3]).all(), "morph: the adult's alpha is kept exactly")
            mo, ma = body_mean(out6["north"], *shapes["north"]), body_mean(a, *shapes["north"])
            check(mo.sum() < ma.sum() - 90, "morph: a mid-tone adult gets a visibly darker morph", (mo, ma))
            check(R.delta_e(R.load(adult["east"]), out6["east"]) >= R.MIN_DELTA_E, "morph: it reads as another look")
            ink = (a[..., 3] > 0) & (a[..., :3].sum(-1) < 60)
            check(np.abs(out6["north"][ink][:, :3].astype(int) - a[ink][:, :3].astype(int)).max() <= 2,
                  "morph: the adult's ink keeps its colour")
            out7, info7 = R.recolour_any(dark_adult, save(dd, "var_dark_same", animal(*shapes["east"], (31, 29, 33))))
            mo = body_mean(out7["north"], *shapes["north"])
            check(info7["method"] == "morph" and mo.sum() > 3 * 31 + 90, "morph: a dark adult gets a pale morph",
                  (info7, mo))
        except R.Refused as e:
            check(False, "a pattern-only variant: a colour morph of the adult", e)

        grey = np.full((32, 32, 4), (160, 160, 160, 255), dtype=np.uint8)
        grey_adult = {f: save(td, f"grey_{f}", grey) for f in R.FACINGS}
        empty_east = save(td, "var_empty", np.zeros_like(grey))
        try:
            morphed, info = R.recolour_any(grey_adult, empty_east)
            check(info["method"] == "morph" and R.delta_e(grey, morphed["east"]) >= R.MIN_DELTA_E,
                  "an unreadable drawn palette falls back to a distinct morph", info)
        except R.Refused as e:
            check(False, "an unreadable drawn palette falls back to a distinct morph", e)

        # thin mid-dark shading is not ink: in a pale morph it moves with its body, never a dark speck (Krizzak,
        # Silooth, Whisperbird: 2026-12-08 judge STYLE_OFF "hard black pixel clusters the recolour made")
        ld = td / "shade"
        ld.mkdir()

        def shaded(w, h, body):
            a = animal(w, h, (78, 72, 84))                # a mid-dark body (L about 31): the morph makes it paler
            a[30:66, 30] = (*body, 255)                   # a thin mid-dark shading line, L about 20
            return a
        sh_adult = {f: save(ld, f"adult_{f}", shaded(*shapes[f], (52, 48, 56))) for f in R.FACINGS}
        a0 = np.asarray(Image.open(sh_adult["south"]).convert("RGBA"))
        check(R.ink_mask(a0.astype(np.float64))[34:62, 30].all(), "test set-up: the shading line is thin ink")
        try:
            out8, info8 = R.recolour_any(sh_adult, save(ld, "var", shaded(*shapes["east"], (52, 48, 56))))
            line = out8["south"][34:62, 30, :3].astype(int).sum(-1).mean()
            body_ = body_mean(out8["south"], *shapes["south"])
            check(info8["method"] == "morph" and line > 3 * 52 + 60,
                  "a thin mid-dark shading line moves with a pale morph (no dark speck)", (info8, line, body_))
            a = np.asarray(Image.open(sh_adult["south"]).convert("RGBA"))
            ink = (a[..., 3] > 0) & (a[..., :3].sum(-1) < 40)
            check(np.abs(out8["south"][ink][:, :3].astype(int) - a[ink][:, :3].astype(int)).max() <= 2,
                  "near-black ink still keeps its colour in a pale morph")
        except R.Refused as e:
            check(False, "a thin mid-dark shading line moves with a pale morph (no dark speck)", e)

        # the driver: a recolour's siblings panel is the pictures it was made from (RustNipperJuv was judged against
        # the RustNipper adult: SIBLING_MISMATCH on a form it copied from RustNipperJuv's own kept views)
        import xart_drive as X
        sib = X.recolour_siblings({"adult": {"east": "a/E.png", "south": "a/S.png", "north": "a/N.png"}})
        check([Path(x).name for x in sib] == ["S.png", "E.png", "N.png"] and all(Path(x).is_absolute() for x in sib),
              "driver: a recolour's siblings are its own adult views, south east north", sib)

        # the driver: a written set is found and makes the look RECOLOURED (judgeable without drawn N/S)
        import xart_drive as X
        with patch.object(X, "data", lambda: td / "data"):
            (td / "data").mkdir()
            check(X.recoloured_images("RM_Foo__variant") is None, "driver: no set written reads None")
            X.write_recoloured("RM_Foo__variant", out, {"overlap": ov, "east_job": "xart_RM_Foo_variant_v2_east"})
            imgs = X.recoloured_images("RM_Foo__variant")
            check(imgs is not None and set(imgs) == set(R.FACINGS) and all(Path(p).is_file() for p in imgs.values()),
                  "driver: a written set reads back one file per facing", imgs)
            row = {"race": "RM_Foo", "slot": "variant", "look": "variant", "install_mod": "RimMandrake/NoSuchMod",
                   "tex_path": "T/RM_FooVariant", "facings": "east;south;north", "job_id": "xart_RM_Foo_variant_v1"}
            check(X.look_status(row, td / "q", set()) == "RECOLOURED", "driver: a recoloured, uninstalled variant reads RECOLOURED",
                  X.look_status(row, td / "q", set()))
            # refile --failed never queues a drawn redraw of a view the recoloured look no longer needs
            import json as _json
            from types import SimpleNamespace
            qd = td / "q"
            (qd / "failed").mkdir(parents=True)
            for f in ("south", "north"):
                (qd / "failed" / f"xart_RM_Foo_variant_v1_{f}.json").write_text(_json.dumps({"id": f"xart_RM_Foo_variant_v1_{f}"}))
            with patch.object(X, "artpipe", lambda: qd), patch.object(X, "held", lambda: set()), \
                    patch.object(X, "commission_rows", lambda: [row]):
                try:
                    X.cmd_refile(SimpleNamespace(from_run=None, failed=True, dry_run=True))
                    n = len(_json.loads((td / "data" / "refile_rows.json").read_text()))
                except Exception as e:      # noqa: BLE001 — a crash on the planted job is a red too
                    n = repr(e)
            check(n == 0, "driver: refile --failed leaves the failed drawn views of a recoloured look alone", n)
            young = dict(row, slot="young", look="young", job_id="xart_RM_Foo_young_v1")
            check(X.look_status(young, td / "q", set()) != "RECOLOURED",
                  "driver: a young look not routed to the recolour cannot read RECOLOURED")
            X.write_recoloured("RM_Foo__young", out, {"overlap": ov})
            check(X.look_status(young, td / "q", set()) != "RECOLOURED",
                  "driver: a young look with pictures but no route still cannot read RECOLOURED")
            with patch.object(X, "routes", lambda: {"deferred": {}, "recolour": ["RM_Foo__young"]}):
                check(X.look_status(young, td / "q", set()) == "RECOLOURED",
                      "driver: a young look routed to the recolour (deferred.json `recolour`) reads RECOLOURED")

    print(f"\n{'FAIL' if FAILS else 'PASS'}: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
