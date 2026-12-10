## spec

Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part E. Read the whole page first; the user's words are on the items that the page's last section names.
Write the boundary page before the code (`CLAUDE.md` §Code is clean when its promises are tested). Build on what
exists. A defect with a known fix that you meet is fixed in your run. Switch the built thing on; do not ship it disabled.

Change the walk save builder (`walk_stage.py`, the mods' `walk_save.py` and station scripts) so that stations are grouped by what they deal with, the groups lie in a line, numbers rise in walking order, a signpost at the start lists the groups with their number ranges, and a station exists only when a bar or an open issue is decided there. Each label carries its number, its question and its open issues. First real case: the Gimme Some Slack 0.4.0 walk save (51 stations); the user said: "I spend a lot of time searching for 'where the heck is 54 anyway?'"

## verify

Acceptance test: a selftest where a station list with mixed topics comes out grouped, with numbers that rise along the line and no station without a bar or open issue; red before the change on the Gimme Some Slack 0.4.0 station list (`review/stations_040.py`). Live: the rebuilt Gimme Some Slack walk save, or UNRUN with its command.
