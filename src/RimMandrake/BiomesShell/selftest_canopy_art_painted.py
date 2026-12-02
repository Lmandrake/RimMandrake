#!/usr/bin/env python3
"""canopy_art.py never installs derived stand-ins over a tree whose trunk and canopy pools are painted.

RM_SweetlineTree's 14 trunk/canopy pairs were painted and judged (SWEETLINE_CANOPY_REDRAW_TRUNKS_THAT_EARN_IT).
The art ledger refuses a mechanical install only over owner-kept art, so without this refusal one ordinary run of
the script would replace every painted pair. The check stubs artledger and counts the installs.
"""
import os
import sys
import tempfile
import types

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    calls = []
    stub = types.ModuleType("artledger")
    stub.install_image = lambda dest, img, **kw: calls.append(kw.get("dry_run")) or {"status": "stub"}
    sys.modules["artledger"] = stub
    import canopy_art
    with tempfile.TemporaryDirectory() as tmp:
        tile = Image.new("RGBA", (8, 8))
        canopy_art.build = lambda name: [(os.path.join(tmp, f"{name}{i}.png"), tile) for i in range(2)]
        rc = canopy_art.main(["RM_SweetlineTree"])
        ok = rc != 0 and not calls
        print(("PASS" if ok else "FAIL") + f" painted RM_SweetlineTree: rc={rc}, installs attempted={len(calls)}")

        calls.clear()
        rc = canopy_art.main(["RM_SweetlineTree", "--over-painted"])
        ok2 = rc == 0 and calls == [False, False]
        print(("PASS" if ok2 else "FAIL") + f" --over-painted can install: rc={rc}, dry_run values={calls}")

        calls.clear()
        sheet = os.path.join(tmp, "preview.png")
        rc = canopy_art.main(["RM_SweetlineTree", "--sheet", sheet])
        sheet_exists = os.path.isfile(sheet)
        sheet_ok = rc == 0 and sheet_exists and not calls
        print(("PASS" if sheet_ok else "FAIL") + f" --sheet: rc={rc}, wrote sheet={sheet_exists}, installs attempted={len(calls)}")

        calls.clear()
        rc = canopy_art.main(["RM_SweetlineTree", "--dry-run"])
        dry_run_ok = rc == 0 and len(calls) == 2 and all(value is True for value in calls)
        print(("PASS" if dry_run_ok else "FAIL") + f" --dry-run: rc={rc}, dry_run values={calls}")
    return 0 if ok and ok2 and sheet_ok and dry_run_ok else 1


if __name__ == "__main__":
    sys.exit(main())
