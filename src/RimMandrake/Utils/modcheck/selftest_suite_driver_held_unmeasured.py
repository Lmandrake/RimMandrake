#!/usr/bin/env python3
"""Selftest: a bridge call that the client refused before it was sent is no answer from the mod, so modcheck reads it
UNMEASURED (harness), never FAIL.

Evidence (Steve1, 2026-12-15 07:38, line RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_2): the game lock
passed to another run while sc_grass_regrows ran; its rows regrow_dry_watered_vanilla and plant_density_one_control_map
read FAIL "DriverHeldError: refusing jawa/mod_settings_field: the driver lock is held by ...". The client raises the
same five refusals that scene_world.py already counts as refused-before-sent (DriverHeldError, DeadlineError,
UnknownParameterError, RetiredToolError, IndeterminateError). An assert or ExpectationFailed still FAILs.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.dirname(HERE)
for p in (HERE, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)
import suite as S  # noqa: E402
import rimbridge_client as rb  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%-5s %s%s" % ("PASS" if cond else "FAIL", name, (" -- %s" % detail) if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


class HeldSession:
    def call(self, tool, **kwargs):
        raise rb.DriverHeldError("refusing %s: driver lock held" % tool)


ctx = S.TestContext(HeldSession())
with ctx.component("driver_held"):
    ctx.bridge_call("jawa/mod_settings_field", action="get", field="fireClockEnabled")
row = ctx.components[-1]
check("a refused bridge call records an UNMEASURED harness row",
      row.verdict == S.UNMEASURED and row.suspected_cause == "HARNESS" and "DriverHeldError" in row.detail,
      "%s %s" % (row.verdict, row.detail))

for cls in (rb.DriverHeldError, rb.DeadlineError, rb.UnknownParameterError, rb.RetiredToolError,
            rb.IndeterminateError):
    check("%s is a harness error (UNMEASURED, never FAIL)" % cls.__name__, S._is_harness_error(cls))
# must stay green: what says the mod misbehaved still FAILs
for cls in (AssertionError, S.ExpectationFailed, ValueError):
    check("%s stays a finding (FAIL)" % cls.__name__, not S._is_harness_error(cls))
check("the bridge's bare RimBridgeError (a tool that answered success=false) stays a finding",
      not S._is_harness_error(rb.RimBridgeError))

print("FAIL: %d failure(s)" % len(FAILS) if FAILS else "PASS: 0 failure(s)")
sys.exit(1 if FAILS else 0)
