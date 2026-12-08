#!/usr/bin/env python3
"""Class guard for RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS.

A look's scope and overmeasure's relation must read "touched" the same way. The class: a line item whose live scene
names a shared entry file (`file` + `entry`, e.g. Ignition's validation.py) stays out of the scope of a later look when only
an unrelated function of that file changed, and comes back when its own entry changed. Ignition 0.2.0 look
LOOK-Ignition-blind_round-1-7542cf listed 5 such bars, because scope read the whole `file` as touched.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "acceptance"))
import look_scoping_untouched_passed_accept as A  # noqa: E402

A.t_shared_entry_file_unrelated_change_is_untouched()
if A.FAILS:
    print("FAIL selftest_look_scope_matches_overmeasure: %s" % ", ".join(A.FAILS))
    sys.exit(1)
print("PASS selftest_look_scope_matches_overmeasure")
