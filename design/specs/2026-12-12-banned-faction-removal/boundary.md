# BOUNDARY: a removed banned faction stays absent

Code: `src/RimMandrake/Utils/banned_factions.py` and `src/RimMandrake/Utils/factions/banned_factions.json`, and `src/RimMandrake/Utils/selftest_banned_factions.py`.
Test: `python3 src/RimMandrake/Utils/selftest_banned_factions.py`.

LeaningScrub's locked plan removes its farmer-faction tombstone and historical preservation. The ban registry still marked that deleted definition as a loadable `banish` entry, so the repository guard and its fixture builder raised FileNotFoundError. The registry keeps the named ban with `disposition: removed`; absence is the promised result. No save is edited by this checker.

Offline simulation: yes. Authored XML, def-dump JSON and save XML decide the distinction between absent and retained hidden definitions/instances. The fixtures do not certify a running game's current dump or save.

## PROMISES

- **removed_source_absent**: check-repo passes a removed definition's absence without opening its former source file. Other registry bans retain their checks.
- **removed_source_reintroduced**: check-repo refuses a removed faction definition or production reference, including a reintroduced definition at its former allowlisted path. The reference allowlist does not exempt a removed name. XML/C# comments remain nonreferences.
- **removed_dump_loaded**: check-dump refuses any loaded FactionDef whose disposition is removed, including one with every banish field set. Absence passes only with the existing nonempty-dump measurement rules.
- **removed_save_present**: check-save refuses any instance of a removed faction, including hidden, defeated instances without world objects. The existing no-factions UNMEASURED reading remains.
- **banish_stays_strict**: existing banish and supplier_cut entries retain their disabling fields, trader/content-cut checks and save requirements. A hidden/defeated TradersGuild remains a valid banished control; a visible or undefeated one fails.

Range: removed source absent, fully disabled definition reintroduced at its old path, definition relocated to another source path, loaded definition hidden/disabled, save instance hidden and defeated or visible, and unrelated nonempty definitions/factions. Existing field/trader/content-cut mutants run alongside these cases. The fixture copier skips an own_def_file only for disposition removed; a missing banish definition remains a failure. Every reported fixture count comes from the executed checks; the permitted escaped violation count is zero.
