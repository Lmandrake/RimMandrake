"""Offline checks for the fallen-wire captures and sweep picture."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tools import fallen_hang_more_dirs as capture
from tools import fallen_hang_sweep as sweep


class FallenCaptures(unittest.TestCase):
    def stage(self, missing_wire=False, missing_shot=False):
        bridge = Mock()
        with tempfile.TemporaryDirectory() as out, patch.object(capture.VA, "A", return_value=bridge), \
                patch.object(capture.V, "ops") as ops, patch.object(capture.V, "shot") as shot:
            def probe(command):
                sites = ops.call_args.args[1]
                if command == "census":
                    return {"anchors": [{"x": x, "z": z, "id": i} for i, (x, z) in enumerate(sites)]}
                if command == "fallenpts":
                    wires = [{"at": sites[i], "pts": [sites[i], sites[1 if i < 3 else 4]]} for i in (0, 2, 3, 5)
                             if i != 5 or not missing_wire]
                    return {"wires": wires}

            bridge.ap.side_effect = probe
            source = Path(out, "source.png")
            source.write_bytes(b"capture")
            shot.side_effect = [source, source, source, None if missing_shot else source]
            result = capture.main(out)
            if missing_wire:
                shot.assert_not_called()
            if not missing_wire and not missing_shot:
                self.assertEqual(len(list(Path(out).glob("fw_*.png"))), 4)
            return result

    def test_missing_anchor_wire(self):
        self.assertNotEqual(self.stage(missing_wire=True), 0)

    def test_missing_capture(self):
        self.assertNotEqual(self.stage(missing_shot=True), 0)

    def test_complete(self):
        self.assertEqual(self.stage(), 0)


class FallenPicture(unittest.TestCase):
    def test_touchdown(self):
        pts = [(0, 3), (0, 1), (1, 0)]
        for index, expected in [(-1, []), (2, [([1], [0])])]:
            with self.subTest(index=index):
                ax = Mock()
                sweep.draw_case(ax, {"base": (0, 0), "tips": [pts[0]], "brk": (2, 0),
                                     "lays": [{"pts": pts, "groundFrom": index}]}, 0.1)
                markers = [call.args for call in ax.plot.call_args_list if call.kwargs["marker"] == "."]
                self.assertEqual(markers, expected)
                ribbons = [call.args[0] for call in ax.add_patch.call_args_list if isinstance(call.args[0], sweep.Polygon)]
                self.assertEqual(len(ribbons), 1)


if __name__ == "__main__":
    unittest.main()
