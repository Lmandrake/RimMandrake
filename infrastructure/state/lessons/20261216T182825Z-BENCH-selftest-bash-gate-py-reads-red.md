selftest_bash_gate.py reads red (scan: signals set(), expected {'block_blind_scan'}) on a host where the measuring-large-artifacts skill is not under MEASURE_SKILL_HOME, ~/.claude/skills/ or beside the repo parent (e.g. a Mac waste clone under ~/ClaudeWork): block_blind_scan fails open there. Set MEASURE_SKILL_HOME=~/dev/MandrakeWorkflows/skills/measuring-large-artifacts before calling the red a regression.
item: NONE
home: NONE
