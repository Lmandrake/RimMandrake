"""Exercise repeated captures into one folder without a running game."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cord_texture_capture as cords
import wall_face_over_wall_live as faces


class CaptureFreshness(unittest.TestCase):
    def setUp(self):
        self.names = []
        bridge = SimpleNamespace(RimBridge=lambda *_: self, resolve_endpoint=lambda: (None, None, None))
        self.enterContext(patch.dict(sys.modules, {"rimbridge_client": bridge}))
        self.enterContext(patch.object(sys, "path", sys.path[:]))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def call(self, method, args):
        self.assertEqual("rimworld/screenshot_cell_rect", method)
        name = args["fileName"]
        self.names.append(name)
        return {"success": True, "path": name + ".png"}

    def test_cord_capture_uses_a_fresh_filename(self):
        for _ in range(2):
            cords.capture("screenshots", "station")
        self.assertEqual(2, len(set(self.names)), self.names)

    def test_wall_captures_use_fresh_filenames(self):
        with patch.object(faces, "census", return_value=[]), patch.object(faces, "band_diff", return_value=8):
            for _ in range(2):
                self.assertEqual(0, faces.main(["--capture", "screenshots", "--name", "wall"]))
        self.assertEqual(4, len(set(self.names)), self.names)


if __name__ == "__main__":
    unittest.main()
