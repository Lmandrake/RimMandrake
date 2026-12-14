import ast
import base64
import glob
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest


HERE = Path(__file__).resolve().parent


class SamplerTests(unittest.TestCase):
    def test_single_tps_record(self):
        source = HERE / "sample.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        game_state = next(node for node in tree.body
                          if isinstance(node, ast.FunctionDef) and node.name == "game_state")
        namespace = dict(glob=glob, json=json, os=os, time=time)
        exec(compile(ast.Module(body=[game_state], type_ignores=[]), str(source), "exec"), namespace)
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "tps" / "tps_test.jsonl"
            log.parent.mkdir()
            log.write_text('{"kind":"sample","state":"Playing"}\n', encoding="utf-8")
            result = namespace["game_state"](directory)
        self.assertEqual(result.get("sample", {}).get("state"), "Playing")

    def test_gpu_counter_failure_reports_unavailable_memory(self):
        script = r"""
function Get-CimInstance { @{FreePhysicalMemory=1MB; TotalVisibleMemorySize=2MB} }
function Get-Counter { throw 'GPU counter unavailable' }
function Get-Process {
    [pscustomobject]@{ProcessName='RimWorld'; Id=42; PrivateMemorySize64=1GB; WorkingSet64=1GB}
}
"""
        script += (HERE / "mem4.ps1").read_text(encoding="utf-8")
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-EncodedCommand", encoded],
            capture_output=True, text=True, check=True, timeout=30,
        )
        self.assertIn("GPU_COUNTER_ERR GPU counter unavailable", result.stdout)
        self.assertIn("gpu_ded_MB=unavailable ", result.stdout)
        self.assertIn("GPU_DED_ALL_MB=unavailable", result.stdout.splitlines())


if __name__ == "__main__":
    unittest.main()
