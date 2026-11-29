# WB-pipeline-publish-line-20261129-035153 (pipeline:publish-line)

One member. Step A: 1 keep (still live: SteveDesktop's store held 68 of 265 newest records with an unseen read, 18 with
`git ls-files` first). Step B: shaped with `cmd:python3 design/specs/2026-11-26-door-reads/acceptance_ls_files_listing.py`,
seen red. Step C: built and published.

| member | outcome | commits |
|---|---|---|
| RIMMANDRAKE_NARROW_DOOR_UNSEEN_READS_SIXTY_EIGHT_RECORDS_TWENTY_KINDS | closed: a plain `git ls-files` is a listing that only an added or deleted path touches; `systemctl` queries and `journalctl` read no file of the tree; a magic pathspec after `--` is unknown (a fault of before); a rename's old path counts as changed | 2667998448, polish 0a721874a4, measure b7f0af90da, 25ee9871f3 |

Reading: newest records with an unseen read 68 -> 56 (none of the plain `ls-files` or `systemctl show` records written
by the new code). Door runs on `door_reads.py` changes: 92 and then 106 of 264 left out. The kinds left (`git clone`,
`fetch`, shells, test-made `/bin/sh` stubs, unhooked Python, `cat-file --batch`) have no sound narrower record under a
Python audit hook (the reads happen outside the tree or on stdin).

Next context needs nothing: the member has its outcome. Context: one group.
