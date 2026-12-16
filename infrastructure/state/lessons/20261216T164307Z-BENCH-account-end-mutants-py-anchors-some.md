account_end_mutants.py anchors some mutants on source text in OTHER files (control.py): a rewrap there makes the mutant MISSED with 'anchor found 0 times' while selftest_account_end stays green, so a drift reads as a coverage hole; re-anchor on the current line, do not weaken the test. The mutant run takes ~10+ min on the Mac.
home: NONE
