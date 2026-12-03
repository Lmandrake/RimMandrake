"""Check that the Explosive Growth harness restores its settings after a failed proof."""
import validation as V
from modcheck import TestContext


class FakeSession:
    def __init__(self):
        self.calls = []

    def call(self, tool, *, method, **kwargs):
        if tool != "jawa/static_call":
            raise AssertionError(f"unexpected fixture call {tool}")
        self.calls.append(method)
        enabled = method == "ProofTestScopeAllOn"
        if not enabled:
            self.ctx.upstream_failed = True
            self.ctx.upstream_reason = "UNMEASURED: scope reading failed"
        return {"result": f"testScopeAll={enabled} biomeInScope={enabled}"}


def main():
    failures = []
    if dict(V.DEFAULTS).get("fireDryMultiplier") != 1.0 or (
        "fireDryMultiplier", 1.0, 0.5
    ) not in V.FLIPS:
        failures.append("fireDryMultiplier missing from setting restore and round trip")

    fake = FakeSession()
    fake.ctx = TestContext(fake)
    V.scope_native_only.__wrapped__(fake.ctx)
    if fake.calls != ["ProofTestScopeAllOff", "ProofTestScopeAllOn"] or getattr(fake, "_eg_scope_all", None) is not True:
        failures.append(f"scope cleanup did not reach the bridge after upstream failure: {fake.calls}")
    if failures:
        print("FAIL " + "; ".join(failures))
        return 1
    print("PASS fire-dry setting round trip and scope cleanup")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
