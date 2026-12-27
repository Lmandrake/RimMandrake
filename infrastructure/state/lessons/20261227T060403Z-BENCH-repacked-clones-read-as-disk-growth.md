A census of disk growth by file date counts a repacked git clone as new data: on 2026-12-26 the clones under /home/mandrake/rm read 120 GB born in six days, and about 90 GB of it was old history in rewritten packs. Compare 'git count-objects -vH' between clones and count only what no other clone holds, before you name a clone as the cause of a full disk.
item: RIMMANDRAKE_FIND_WHAT_EATS_ABOUT_40_GB_A_DAY_OF
home: infrastructure/state/facts/instrument_traps.md
