#!/usr/bin/env python3
"""selftest_nonart_sheet.py — the non-art route accepts a checked non-art sheet and still refuses every art-sheet shape."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nonart_sheet as NA  # noqa: E402
sys.path.insert(0, str(HERE.parent))
import unmeasured_exit as UE  # noqa: E402
import serve_gated as SERVE  # noqa: E402

FAILS = []


def check(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


TEMPLATE = NA.SKILL_ASSETS / "sheet_template.html"
ROWS = ("ROW_A", "ROW_B")


def fixture():
    """A small review sheet built from the review-sheets template, and its decisions. Built here, never read from Transient/
    (its old fixture, a 2026-10-09 sheet in Transient/, is gone, and the test then SKIPped and passed for nothing)."""
    html = TEMPLATE.read_text()
    items = [{"id": r, "group": "g", "label": r.lower(), "effect": "keeps the row " + r + " as it is", "prefill": "keep", "pic": ""} for r in ROWS]
    html = re.sub(r'(<script id="ITEMS"[^>]*>).*?(</script>)', lambda m: m.group(1) + json.dumps(items) + m.group(2), html, count=1, flags=re.S)
    dec = {"sheetId": "x", "reviewStatus": {"state": "ruled", "by": "owner", "at": "2026-10-09"},
           "decisions": {r: {"decision": "keep", "note": "", "prefill": "keep"} for r in ROWS}}
    return html, dec


def write_sprite(path: Path) -> None:
    """A cut-out sprite (transparent corners, opaque middle): game_art's pixel probe calls it game art."""
    from PIL import Image
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    for x in range(16, 48):
        for y in range(16, 48):
            im.putpixel((x, y), (200, 120, 40, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def main():
    if not TEMPLATE.is_file() or not (NA.SKILL_ASSETS / "check_sheet.py").is_file():
        print("COULD NOT LOOK: review-sheets skill template or check_sheet.py absent (outside this repo) - %s"
              % UE.UNMEASURED_PHRASE)
        return UE.UNMEASURED_RC
    base, dec = fixture()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        def put(name, html, d=None, sub=""):
            dd = td / sub
            dd.mkdir(exist_ok=True, parents=True)
            sp = dd / f"{name}.html"
            sp.write_text(html)
            dj = json.loads(json.dumps(d if d is not None else dec))
            dj["sheetId"] = name
            dp = dd / f"{name}.decisions.json"
            dp.write_text(json.dumps(dj))
            return sp, dp

        # a sheet whose picture is a cut-out sprite is GAME ART: declared non-art it must be refused
        # (owner card 2026-10-11 - a declaration never exempts game art)
        write_sprite(td / "pics" / "sprite.png")
        art = base.replace("</body>", '<img src="pics/sprite.png"></body>', 1)
        check(art != base, "fixture: the art sheet carries a picture")
        sp, dp = put("declared_art_sheet", NA.declare(art))
        ok, msg = NA.verify(sp, dp)
        check(not ok and "GAME ART" in msg, "a game-art sheet declaring itself non-art is refused (" + msg[:60] + ")")
        good = NA.declare(base)
        sp, dp = put("ok_sheet", good)
        check(NA.verify(sp, dp)[0], "declared non-art sheet with valid decisions passes")
        # Give the synthetic sheet a complete pre-review so only server startup needs a stub.
        record = SERVE.PR.init(sp, "judge:selftest")
        prereview = json.loads(record.read_text())
        prereview["caught"] = "nothing"
        for row in prereview["rows"].values():
            row["verdict"] = "OK"
        record.write_text(json.dumps(prereview))
        argv = ["--no-open", "--sheet", str(sp), "--decisions", str(dp)]
        with patch.object(SERVE, "serve_with_followed_guard", return_value=0) as serve:
            rc = SERVE.main(argv)
        check(rc == 0 and serve.called, "serve_gated hands a checked non-art sheet to the server")
        invalid = json.loads(dp.read_text())
        invalid["decisions"]["NOT_A_ROW"] = {"decision": "keep", "note": "", "prefill": "keep"}
        dp.write_text(json.dumps(invalid))
        with patch.object(SERVE, "serve_with_followed_guard", return_value=0) as serve:
            rc = SERVE.main(argv)
        check(rc == 4 and not serve.called, "serve_gated refuses an unknown decision row before serving")
        sp, dp = put("undeclared_sheet", base)
        ok, msg = NA.verify(sp, dp)
        check(not ok and "declaration" in msg, "undeclared sheet is refused by the non-art checks")
        sp, dp = put("stamped_sheet", NA.declare(base).replace("<head>", '<head>\n<meta name="scaled-review-gate" content="v1 sha256:00">', 1))
        ok, msg = NA.verify(sp, dp)
        check(not ok and "art sheet" in msg, "a stamped art sheet cannot be served as non-art")
        sp, dp = put("ffar_sheet", good, sub="biome_ffar")
        ok, msg = NA.verify(sp, dp)
        check(not ok and "biome_ffar" in msg, "a biome_ffar sheet cannot be served as non-art")
        # a row whose TEXT mentions biome_ffar (a conversation record quoting a path) is not an art sheet; a picture
        # or link that points into biome_ffar still is
        prose = NA.declare(base.replace("keeps the row ROW_A", "a peer quoted url(biome_ffar/img/a.png) and Transient/biome_ffar/scale.json in the conversation", 1))
        sp, dp = put("prose_sheet", prose)
        ok, msg = NA.verify(sp, dp)
        check(ok, "a sheet whose row prose mentions biome_ffar is not refused as art (" + msg[:70] + ")")
        for name, pic in (("ffar_img", '<img src="../biome_ffar/img/a.png">'), ("ffar_href", '<a href="biome_ffar/x_sheet.html">x</a>'),
                          ("ffar_css", '<div style="background:url(biome_ffar/img/a.png)"></div>')):
            sp, dp = put(name, NA.declare(base.replace("</body>", pic + "</body>", 1)))
            ok, msg = NA.verify(sp, dp)
            check(not ok and "biome_ffar" in msg, "a sheet whose picture or link points into biome_ffar is refused (" + name + ")")
        thumb = NA.declare(base.replace('"pic": ""', '"thumb": "Transient/biome_ffar/img/a.png"', 1))
        sp, dp = put("ffar_thumb", thumb)
        ok, msg = NA.verify(sp, dp)
        check(not ok and "biome_ffar" in msg, "a row thumb that points into biome_ffar is refused")
        nested = NA.declare(base.replace('"pic": ""', '"trueSize": {"img": "biome_ffar/img/a.png"}', 1))
        sp, dp = put("ffar_nested", nested)
        ok, msg = NA.verify(sp, dp)
        check(not ok and "biome_ffar" in msg, "a nested row image that points into biome_ffar is refused")
        bad = json.loads(json.dumps(dec))
        bad["decisions"]["NOT_A_ROW"] = {"decision": "x"}
        sp, dp = put("badrow_sheet", good, bad)
        ok, msg = NA.verify(sp, dp)
        check(not ok and "NOT_A_ROW" in msg, "decision row absent from the sheet is refused")
        bad = json.loads(json.dumps(dec))
        bad["reviewStatus"] = {}
        sp, dp = put("badstatus_sheet", good, bad)
        check(not NA.verify(sp, dp)[0], "missing reviewStatus.state is refused")
        sp, dp = put("badid_sheet", good)
        j = json.loads(dp.read_text())
        j["sheetId"] = "other"
        dp.write_text(json.dumps(j))
        check(not NA.verify(sp, dp)[0], "sheetId not matching the file stem is refused")
        sp, dp = put("broken_sheet", good.replace('<script id="ITEMS"', '<script id="XITEMS"'))
        check(not NA.verify(sp, dp)[0], "a sheet without ITEMS is refused")
        # serve_gated wiring: undeclared and stamp-less art-looking sheet still exits 4
        sp, dp = put("art_sheet", base)
        r = subprocess.run([sys.executable, str(HERE / "serve_gated.py"), "--no-open", "--sheet", str(sp), "--decisions", str(dp)],
                           capture_output=True, text=True, timeout=30)
        check(r.returncode == 4 and "gate stamp" in r.stderr, "serve_gated still refuses an undeclared, unstamped sheet (exit 4)")
        sp, dp = put("lying_sheet", NA.declare(base).replace("<head>", '<head>\n<meta name="scaled-review-gate" content="v1 sha256:00">', 1))
        r = subprocess.run([sys.executable, str(HERE / "serve_gated.py"), "--no-open", "--sheet", str(sp), "--decisions", str(dp)],
                           capture_output=True, text=True, timeout=30)
        check(r.returncode == 4, "serve_gated refuses a sheet with a bad art stamp even if it also claims non-art")
    print(f"{'FAILED' if FAILS else 'ALL PASS'} ({len(FAILS)} failing)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
