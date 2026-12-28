"""An invalid tile ID in the repaint CSV must produce a RED verdict."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import make_plan


class CheckTest(unittest.TestCase):
    def test_out_of_range_tile_ids(self):
        world = make_plan.World()
        original = (Path(make_plan.HERE) / 'tiles.csv').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / 'tiles.csv'
            for tile in (-1, world.n):
                with self.subTest(tile=tile):
                    csv_path.write_text(original + f'{tile},{make_plan.ABYSS}\n', encoding='utf-8')
                    output = io.StringIO()
                    with patch.object(make_plan, 'World', return_value=world), \
                         patch.object(make_plan, 'HERE', tmp), contextlib.redirect_stdout(output):
                        with self.assertRaises(SystemExit) as result:
                            make_plan.check()
                    self.assertEqual(result.exception.code, 1)
                    self.assertIn('RED:', output.getvalue())
                    self.assertIn(str(tile), output.getvalue())


if __name__ == '__main__':
    unittest.main()
