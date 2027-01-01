Parallel helpers that share one machine must not write scripts to fixed names in /tmp: two of eight sorting helpers overwrote each other's /tmp/p.py and /tmp/show.py (2026-12-31). Tell each helper in its brief to write no /tmp script, or give each its own scratch folder under the agent storage root; re-check every sheet yourself after a shared-name accident.
item: RIMMANDRAKE_FIX_BEAST_SIZE_MASS_AND_SPEED_AS_THE_FIRST_SET
home: skills/efficient-subagents
