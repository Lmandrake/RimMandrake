# Polish beside boundary.md

- src/RimMandrake/Utils/follow_through.py: 253: `m not in sent` scans a list per message (quadratic); a set of ids would do.
- src/RimMandrake/Utils/follow_through_mutants.py: 94: the control's green reads the literal "PASS 15/15"; a change in the promise count reads HARNESS BROKEN until the literal moves.
