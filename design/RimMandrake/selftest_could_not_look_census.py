#!/usr/bin/env python3
"""The census orders rows by their recorded instant across time zones."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    census = Path(__file__).with_name("could_not_look_census_2026-12-13.py").resolve()
    with tempfile.TemporaryDirectory() as root:
        rows = Path(root) / "design/concepts/Fx/version/in_game/visit_1/rows.jsonl"
        rows.parent.mkdir(parents=True)
        rows.write_text("".join(json.dumps(row) + "\n" for row in (
            {"test": "a", "outcome": "COULD NOT LOOK", "at": "2026-12-13T18:00:00+01:00"},
            {"test": "a", "outcome": "SUCCESS", "at": "2026-12-13T17:10:00Z"},
        )), encoding="utf-8")
        out = subprocess.check_output([sys.executable, str(census)], cwd=root, text=True)
    assert "no_cause 1 1 1 0" in out.splitlines(), out


if __name__ == "__main__":
    main()
