"""Regressions for the locked lee check and the offline tent measurements."""
import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import drawn_shade_smooth as shade


class DrawnShadeTests(unittest.TestCase):
    def test_locked_lee_case_is_registered(self):
        version = Path(__file__).resolve().parents[1]
        table = json.loads((version / "test_table.json").read_text(encoding="utf-8"))
        case = table["tests"]["C_drawn_shade_lee"]["case"]
        program = version.parents[3] / "src/RimMandrake/CreatureBehaviors/Source/SelfTest/Program.cs"
        lines = program.read_text(encoding="utf-8").splitlines()
        self.assertTrue(any(line.strip().startswith(f'Case("{case}",') for line in lines), case)

    def test_blank_tent_loses_all_area_and_nine_centres(self):
        # A missing rectangle leaves the grid shaded and the drawn layer empty.
        draw = shade.draw_new

        def omit_tent(lee, rects, w, h):
            return draw(lee, [], w, h)

        output = io.StringIO()
        with patch.object(shade, "draw_new", omit_tent), patch("sys.argv", ["drawn_shade_smooth.py"]):
            with contextlib.redirect_stdout(output):
                shade.main(kinds=("tent",))
        tents = [line for line in output.getvalue().splitlines() if line.startswith("tent ")]
        self.assertTrue(tents)
        for line in tents:
            self.assertIn("new edge inf area +100%  centres off 9", line)


if __name__ == "__main__":
    unittest.main()
