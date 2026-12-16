"""The standard calm profile cleared every Fire on load in the 2026-12-15 judge run."""
import os
import unittest
from unittest.mock import patch

from northstar import ember_look
import scene


class EmberLookLoad(unittest.TestCase):
    def test_load_preserves_the_saved_catch(self):
        with patch.dict(os.environ, EMBER_LOOK_LOAD="1"), patch.object(scene, "open") as opened:
            ember_look.main()

        needs = opened.call_args.kwargs["needs"]
        self.assertEqual(needs["map"], ember_look.SAVE)
        self.assertIsNone(needs.get("calm"), "scene.open clears fires for every calm profile")
        session = opened.return_value.__enter__.return_value
        session.raw.assert_called_once_with("jawa/quiet_site", action="calm", clear=False,
                                            minutes=240, weather="Clear")


if __name__ == "__main__":
    unittest.main()
