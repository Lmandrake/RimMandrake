#!/usr/bin/env python3
"""Check the tile validation commands on rejected and healthy fixture decks."""
from pathlib import Path
import json
import sys
import tempfile
from unittest.mock import patch

from PIL import Image

import gen_tiles as GT
import seam_strips as SS


def write_pieces(room, style, *, narrow_mid=False, missing_tip=False):
    for piece in SS.PIECES:
        if piece == "tip" and missing_tip:
            continue
        width = GT.T - 1 if piece == "mid" and narrow_mid else GT.T
        tile = Image.new("RGBA", (width, GT.T))
        tile.paste((90, 90, 90, 255), (0, 48, width, GT.T - 48))
        tile.save(room / f"{style}_{piece}.png")


def t_wrong_canvas_reports_and_continues():
    with tempfile.TemporaryDirectory() as tmp:
        room = Path(tmp)
        write_pieces(room, "narrow", narrow_mid=True)
        write_pieces(room, "healthy")
        with patch.multiple(GT, ROOT_DIR=tmp, TILES=tmp, SEAMS=tmp, POSTS=tmp, CABLES=tmp), \
                patch.object(GT.GP, "DECKS", {"narrow": None, "healthy": None}):
            assert GT.main(["gen_tiles.py", "check"]) == 1
        rejected, healthy = json.loads((room / "check.json").read_text())
        assert rejected["key"] == "narrow" and rejected["rejects"] == ["mid canvas (256, 255, 4)"], rejected
        assert healthy["key"] == "healthy" and not healthy["rejects"], healthy


def t_missing_piece_reports_and_continues():
    with tempfile.TemporaryDirectory() as tmp:
        room = Path(tmp)
        write_pieces(room, "missing", missing_tip=True)
        write_pieces(room, "healthy")
        from contextlib import redirect_stdout
        from io import StringIO
        output = StringIO()
        with patch.multiple(SS, OUT=tmp, SOURCES={"missing": None, "healthy": None}), \
                patch.multiple(GT, TILES=tmp, SEAMS=tmp), redirect_stdout(output):
            assert SS.check() == 1
        assert "missing" in output.getvalue() and "missing_tip.png" in output.getvalue(), output.getvalue()
        assert (room / "seams_healthy.png").is_file()


if __name__ == "__main__":
    for test in (t_wrong_canvas_reports_and_continues, t_missing_piece_reports_and_continues):
        if len(sys.argv) == 1 or test.__name__ in sys.argv[1:]:
            test()
            print("PASS", test.__name__)
