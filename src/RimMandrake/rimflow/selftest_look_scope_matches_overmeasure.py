#!/usr/bin/env python3
"""Class guard for RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS.

A look's scope (judge_beside.look_inputs) and overmeasure's look relation must read "touched" the same way: a passed bar
the scope leaves out is the bar overmeasure calls OVER when a look takes it, and a bar the scope owes is never OVER.
Both call judge_beside._item_touched_since. Planted changes, one per known way the two have split:
- an unrelated function of a shared entry file (`file` + `entry`, Ignition's validation.py): Ignition 0.2.0 look
  LOOK-Ignition-blind_round-1-7542cf, 2026-12-07, 5 bars taken;
- another bar's text in the shared bar source (record.json): DirectSun 0.1.0 look LOOK-DirectSun-blind_round-1-387495,
  2026-12-11, 12 bars taken; and the bar's own text, which owes the bar and was OVER to overmeasure;
- a code file that only the other bar reads.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "acceptance"))
import look_scoping_untouched_passed_accept as A  # noqa: E402

A.t_shared_entry_file_unrelated_change_is_untouched()
A.t_bar_source_other_bar_text_change_is_untouched()
if A.FAILS:
    print("FAIL selftest_look_scope_matches_overmeasure: %s" % ", ".join(A.FAILS))
    sys.exit(1)
print("PASS selftest_look_scope_matches_overmeasure")
