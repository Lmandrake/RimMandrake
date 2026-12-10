#!/usr/bin/env python3
"""Guard the endpoint preflight for a conduit starting on bridgeable water.

The game owns terrain affordances and spawning. This offline check reads the
production preflight and guards the branch that admits both bridgeable endpoints
to the router while retaining the refusal for other modes and deep water.
"""
import re
from pathlib import Path

SOURCE = Path(__file__).with_name("JawaBench.BridgeTools") / "JawaBenchMapTools.cs"


def main():
    method = SOURCE.read_text(encoding="utf-8").split("Task<object> ConnectCells(", 1)[1]
    preflight = method.split("Predicate<IntVec3> placeable", 1)[0]
    guard = re.search(
        r'bool bridgeMode\s*=\s*M\s*==\s*"bridge"\s*;.*?'
        r'foreach \(var pair in new\[\] \{ new \{ c = A, which = "from" \}, '
        r'new \{ c = B, which = "to" \} \}\).*?'
        r'bool br\s*=\s*isBridgeable\(pair\.c\);\s*'
        r'if\s*\(bridgeMode\s*&&\s*br\)\s*continue;\s*return Fail\(',
        preflight,
        re.DOTALL,
    )
    if not guard:
        print("FAIL: a bridgeable endpoint must reach the router in bridge mode")
        return 1
    print("PASS: bridgeable endpoints reach the router in bridge mode")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
