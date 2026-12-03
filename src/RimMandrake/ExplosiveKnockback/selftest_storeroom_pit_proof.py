"""Exercise the storeroom proof's evidence output and setting restore without a game."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parent / "proof" / "storeroom_pit_proof.py"


def main():
    def bridge_call(tool, **kwargs):
        if tool in ("jawa/static_call", "jawa/mod_settings_field"):
            return {}
        raise AssertionError(f"unexpected bridge call {tool}")

    namespace = {"__name__": "__main__", "__file__": str(SCRIPT)}
    source = compile(SCRIPT.read_bytes(), str(SCRIPT), "exec")
    bridge = SimpleNamespace(PB=lambda: SimpleNamespace(call=bridge_call))
    proof_gate = SimpleNamespace(require_proof_build=lambda reply: None)
    failures = []
    with tempfile.TemporaryDirectory(prefix="storeroom-proof-") as temp:
        cwd = Path.cwd()
        try:
            os.chdir(temp)
            with patch.dict(sys.modules, proof_hose=bridge, proof_build_gate=proof_gate), patch.object(
                sys, "argv", [str(SCRIPT), "--out", "evidence.json"]
            ), patch.object(sys, "path", list(sys.path)):
                try:
                    exec(source, namespace)
                except SystemExit as exc:
                    evidence = Path("evidence.json")
                    if exc.code != 1 or not evidence.is_file():
                        failures.append("bare output name did not write the refused snapshot verdict")
                    elif json.loads(evidence.read_text())["rows"][0][:2] != ["SETTINGS_SNAPSHOT", "UNMEASURED"]:
                        failures.append("bare output file did not retain the UNMEASURED snapshot verdict")
                except FileNotFoundError as exc:
                    failures.append(f"bare output name crashed: {exc}")
        finally:
            os.chdir(cwd)
    if namespace["restore_player_settings"]({"enabled": True}) != ["enabled"]:
        failures.append("empty restore reply passed as a restored setting")
    if failures:
        print("FAIL " + "\nFAIL ".join(failures))
        return 1
    print("PASS bare output and empty restore reply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
