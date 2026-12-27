#!/usr/bin/env python3
"""The design proof fails if the deferred garrison is defined in source."""
import contextlib
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import warlab_garrison_note_check as check


class DeferredGarrisonTest(unittest.TestCase):
    def test_rejects_design_only_definitions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            subprocess.run(["git", "init", "-q", temp], check=True)
            (root / "src").mkdir()
            note, routes, arc, verdict = (root / name for name in ("note", "routes", "arc", "verdict"))
            note.write_text("\n".join(check.SECTIONS + check.PHRASES + check.EXISTING) +
                            "\nWarLabGarrisonKernel RUT_WarLabRevealedSite\n" + check.BLIND_ROUTE, encoding="utf-8")
            routes.touch()
            arc.touch()
            verdict.write_text(json.dumps({
                "verdict": "ROUND3_AT_BLIND_CHECK",
                "judge_rounds": [{"round": n, "verdict": "REDO"} for n in (1, 2)],
            }), encoding="utf-8")
            source = root / "src" / "Garrison.cs"
            source.write_text("// " + " ".join(check.EXISTING) +
                              "\n// WarLabGarrisonKernel is planned.\n", encoding="utf-8")
            with patch.multiple(check, ROOT=root, NOTE=note, VERDICT=verdict,
                                GONE={note: check.GONE[check.NOTE], routes: check.GONE[check.ROUTES],
                                      arc: check.GONE[check.ARC]}):
                def run_check():
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        status = check.main()
                    return status, output.getvalue()

                subprocess.run(["git", "-C", temp, "add", "src"], check=True)
                status, output = run_check()
                self.assertEqual(status, 0, output)

                with source.open("a", encoding="utf-8") as stream:
                    stream.write("internal static class WarLabGarrisonKernel {}\n")
                (root / "src" / "Sites.xml").write_text(
                    "<Defs><SitePartDef><defName>RUT_WarLabRevealedSite</defName></SitePartDef></Defs>",
                    encoding="utf-8",
                )
                subprocess.run(["git", "-C", temp, "add", "src"], check=True)
                status, output = run_check()
                self.assertEqual(status, 1, output)
                self.assertIn("design-only definition: WarLabGarrisonKernel", output)
                self.assertIn("design-only definition: RUT_WarLabRevealedSite", output)


if __name__ == "__main__":
    unittest.main()
