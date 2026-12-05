# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261205-212625

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_FIX_TIP_CHECK_RED_9FFE1812`: real (selftest_bash_gate.py red on f3e8965388: no observed signal from
  first_line_before_tools, the matcher `*` hook that c012092a876c added). Home pipeline:hooks; shaped
  (`cmd:python3 .claude/hooks/selftest_bash_gate.py`, holds_why). Fixed at d594a9c93a1c: bash_hook_trial.replace_bash
  keeps a hook on every tool beside the gate; the selftest scopes Bash pre-checks to groups naming Bash and asserts
  `*` groups survive activation (red on a planted drop). Page design/specs/2026-12-01-hooks-trial/boundary.md.
  Form repair 074c4447abae: budget tag on selftest_first_line_before_tools.py:109. Fresh read withdrew its findings.
  Closed at 6975b55234.

Next: nothing in this bundle.
