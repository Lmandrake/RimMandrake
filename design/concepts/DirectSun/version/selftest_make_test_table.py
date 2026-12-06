#!/usr/bin/env python3
"""A missing existing C# case becomes work owed to the offline build."""

import io
from pathlib import Path
import runpy
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
PROGRAM = HERE.parents[3] / "src/RimMandrake/CreatureBehaviors/Source/SelfTest/Program.cs"


def main():
    real_open = open

    def open_without_existing_cases(file, *args, **kwargs):
        if file == str(PROGRAM):
            return io.StringIO("")
        return real_open(file, *args, **kwargs)

    with patch("builtins.open", open_without_existing_cases):
        tests = runpy.run_path(str(HERE / "make_test_table.py"))["out"]["tests"]
    for cid in ("C_no_biome_input", "C_cast_length"):
        assert tests[cid]["new"] and tests[cid]["owed_by"], tests[cid]
    print("ALL PASS")


if __name__ == "__main__":
    main()
