#!/usr/bin/env python3
"""Check that Ignition's static validation respects MSBuild wildcard depth."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import validation


class CompileIncludesTests(unittest.TestCase):
    def test_compile_include_wildcard_depth(self):
        with tempfile.TemporaryDirectory() as directory:
            mod = Path(directory)
            source = mod / "Source"
            nested = source / "Kernel" / "Nested"
            nested.mkdir(parents=True)
            (nested / "Extra.cs").touch()
            (nested.parent / "Direct.cs").touch()
            project = source / "Ignition.csproj"
            with patch.multiple(validation, HERE=mod, CSPROJ=project):
                for include, missing in (
                    (r"Kernel\*.cs", ["Kernel/Nested/Extra.cs"]),
                    (r"Kernel\**\*.cs", []),
                ):
                    with self.subTest(include=include):
                        project.write_text(
                            f'<Project><ItemGroup><Compile Include="{include}" />'
                            '</ItemGroup></Project>',
                            encoding="utf-8",
                        )
                        findings = [
                            finding for finding in validation.static_checks()
                            if "missing <Compile Include" in finding
                        ]
                        self.assertEqual(findings, [
                            f'RimMandrake_Ignition.csproj missing <Compile Include="{path}" />'
                            for path in missing
                        ])


if __name__ == "__main__":
    unittest.main()
