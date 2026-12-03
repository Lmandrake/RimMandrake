"""Check that the map mechanics proof explains each missing instrument without a game."""
from types import SimpleNamespace

import validation as V
from modcheck import TestContext


def main():
    proof = dict(V.suite.chains)["map_mechanics"]
    ctx = TestContext(SimpleNamespace())
    proof(ctx)
    rows = ctx.components
    reasons = {row.detail for row in rows}
    if len(rows) < 2 or len(reasons) != len(rows) or any(row.verdict != "UNMEASURED" for row in rows):
        print("FAIL each map mechanics row needs its own UNMEASURED reason:",
              [(row.name, row.verdict, row.detail) for row in rows])
        return 1

    blocked = TestContext(SimpleNamespace())
    blocked.upstream_failed = True
    blocked.upstream_reason = "UNMEASURED: map setup failed"
    proof(blocked)
    if len(blocked.components) != len(rows) or any(
        row.detail != blocked.upstream_reason for row in blocked.components
    ):
        print("FAIL map mechanics overwrote an upstream setup refusal")
        return 1
    print("PASS map mechanics preserves upstream refusals and explains each unmeasured component")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
