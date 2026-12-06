# WB-game-load-errors-20261206-022513 (game:load-errors)

| ticket | class | outcome | commit |
|---|---|---|---|
| FIXTURES_FIX_REST_STILL_COMPRESSED | REFUSED (full-list only) | blocked kind owner until the integration phase, as its parent CHUNKS_FIX_SAVE_ERRORS_NOT_DEAD_NAMES; REFUSED BY BUNDLE note 9e34484e3fa4; shape 6f5ac9ac4beb | 2b05d8508fc (comment fix of save_site in test_site_saves.py) |

Offline readings 2026-12-05: the four v3 saves PASS save_uncompress.py check, the v2 controls FAIL. The pyrelands registry save
(visit5) FAILs the check (2014 compressed cells) but loads true on today's Pyrelands small list (no hash shift measured).

Also: a pre-existing red (selftest_proof_restore_check.py, RM_GraffitiProof_Bundle.cs:130) was handed by note ca6a70a5514 to the live Graffiti run that holds the file.
