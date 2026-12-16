# December 11 diagonal art request: offline disposition

Closes: RIMMANDRAKE_INSTALL_HIS_THREE_APPROVED_DIAGONAL_VIEWS_CRIMSON

The requested installation and Iliss redraw queue were already complete. This disposition changes records only.
The audit read origin/main at be041dbb8207c56a91bf83091be220a1394edebe.

- dfe9272ce87db50463fe0730babe3d5b1b25a287 installed the owner's December 11 picks through art install: Crimson Opee north, swimming Blarth south and north, young Klorslug south and north. Each image hash links to the owner's keep in infrastructure/state/art/events/BENCH.jsonl. The commit changes exactly those five pictures and preserves the side views.
- RIMMANDRAKE_REDRAW_THE_ILISS_SOUTH_AND_NORTH_DIAGONAL_VIEWS was filed on December 12 and closed on 3630c7877b7c9208151eef200379c9f2cdce5235. Both steeper alternatives have ACCEPT records in infrastructure/state/art_eval/runs/iliss_redraw_20261212_r2/decisions.jsonl.
- 7f67fec650d09f5463b54ff8737a0b9612a7d1a9 installed the owner's selected Iliss A redraw. Current Iliss south and north hashes still match that installation and the owner's card records.
- Young Klorslug still has the exact December 11 approved bytes. Crimson Opee north and swimming Blarth south and north have later replacements at 62d2fdb9092720b6c70ed335c620b7bee2755dfb and c0ef3747aeda2a051edce692d0d8dcc7b01318fb. Their art event chains start at the approved December 11 hashes, link to recorded card authority, and end at the current hashes. Production ACCEPT decisions bind those current hashes. This disposition preserves the later work.

The audit is read-only. The historical negative control uses the parent of the install commit and fails on the first missing approved image. The positive run verifies the original installs, current successors, redraw queue and completion, and selected Iliss installation. The audit readings are retrospective; this worker made no art or code fix.

No game, bridge, deploy, or new owner decision was needed for this request. Rendering and deployment were not measured. The Iliss art judge's facing-truth reading was UNMEASURED because its def dump was absent; the recorded owner selection and installed bytes are proven here. This disposition makes no live-quality claim.

Audit command source: `/home/mandrake/rm/runs/conductor_jobs/2072b0b15cbb43e393a0a1882dfb9153/audit.py`.
Captured commands and outputs: `/home/mandrake/rm/runs/conductor_jobs/2072b0b15cbb43e393a0a1882dfb9153/evidence.log`.

## Captured offline readings

```text
$ python3 /home/mandrake/rm/runs/conductor_jobs/2072b0b15cbb43e393a0a1882dfb9153/audit.py --install-ref dfe9272ce8^ --current-ref origin/main
INSTALL_REF fd640e7525004505ef9a486ff595e9db7f07aef7
CURRENT_REF be041dbb8207c56a91bf83091be220a1394edebe
PASS December 11 art install contains five pictures
FAIL approved installed bytes src/RimMandrake/TerminalBiomes/Textures/Things/Pawn/Animal/SeaBeasts/CrimsonOpee/CrimsonOpee_north.png sha256=9a5eab7070c59f4d2a26c3ea772a6582f7723cf1815983eb81cb331227db614c
EXIT 1; EXPECTED 1
$ python3 /home/mandrake/rm/runs/conductor_jobs/2072b0b15cbb43e393a0a1882dfb9153/audit.py --install-ref dfe9272ce8 --current-ref origin/main
INSTALL_REF dfe9272ce87db50463fe0730babe3d5b1b25a287
CURRENT_REF be041dbb8207c56a91bf83091be220a1394edebe
PASS December 11 art install contains five pictures
PASS approved installed bytes src/RimMandrake/TerminalBiomes/Textures/Things/Pawn/Animal/SeaBeasts/CrimsonOpee/CrimsonOpee_north.png sha256=9a5eab7070c59f4d2a26c3ea772a6582f7723cf1815983eb81cb331227db614c
PASS art install links owner keep for src/RimMandrake/TerminalBiomes/Textures/Things/Pawn/Animal/SeaBeasts/CrimsonOpee/CrimsonOpee_north.png
PASS approved installed bytes src/RimStarWars/SWBestiary/Textures/swanimals/Blarth/Blarth_Swimming_south.png sha256=1652d4e82c82ba805ed9ce581024c66a59123686e641ce3f23f94075777a672e
PASS art install links owner keep for src/RimStarWars/SWBestiary/Textures/swanimals/Blarth/Blarth_Swimming_south.png
PASS approved installed bytes src/RimStarWars/SWBestiary/Textures/swanimals/Klorslug/Klorslug_j_south.png sha256=d1ddce7b7c5246b4b6d631abaf91aea262690430b08f11dbed1a80ef36c0a188
PASS art install links owner keep for src/RimStarWars/SWBestiary/Textures/swanimals/Klorslug/Klorslug_j_south.png
PASS approved installed bytes src/RimStarWars/SWBestiary/Textures/swanimals/Blarth/Blarth_Swimming_north.png sha256=446b422f5471360973472cca29731821089a211d164eaafad6d0c4a31bd4bee5
PASS art install links owner keep for src/RimStarWars/SWBestiary/Textures/swanimals/Blarth/Blarth_Swimming_north.png
PASS approved installed bytes src/RimStarWars/SWBestiary/Textures/swanimals/Klorslug/Klorslug_j_north.png sha256=52542d8b55c2b586a8ab8ea89cdc7077b0a1b8348ea464ee3c52ad20cc6ecbc4
PASS art install links owner keep for src/RimStarWars/SWBestiary/Textures/swanimals/Klorslug/Klorslug_j_north.png
PASS original install changed only the requested five pictures; side views preserved
PASS published completion or successor commit dfe9272ce8 is on origin/main
PASS published completion or successor commit 3630c7877b is on origin/main
PASS published completion or successor commit 7f67fec650 is on origin/main
PASS published completion or successor commit 62d2fdb909 is on origin/main
PASS published completion or successor commit c0ef3747ae is on origin/main
PASS authorized successor Things/Pawn/Animal/SeaBeasts/CrimsonOpee/CrimsonOpee_north.png sha256=c177a886ade867cbbfac1f56db9875a4a4a2eafa2b70d9301e5ede77351136c6
PASS current bytes descend from approved install Things/Pawn/Animal/SeaBeasts/CrimsonOpee/CrimsonOpee_north.png sha256=c177a886ade867cbbfac1f56db9875a4a4a2eafa2b70d9301e5ede77351136c6
PASS successor production ACCEPT binds current bytes fauna_capped_whole_20261215_RM_CrimsonOpee_ns_whole_20261215_r2/north
PASS authorized successor swanimals/Blarth/Blarth_Swimming_south.png sha256=f8ca533a609e1aad4e7b611c09a11eaa64c53f4373cbf45185f006fb74d48782
PASS current bytes descend from approved install swanimals/Blarth/Blarth_Swimming_south.png sha256=f8ca533a609e1aad4e7b611c09a11eaa64c53f4373cbf45185f006fb74d48782
PASS successor production ACCEPT binds current bytes fauna_capped_whole_20261215_RSW_Blarth__Blarth_Swimming_n_whole_20261215_r2/south
PASS current approved bytes preserved src/RimStarWars/SWBestiary/Textures/swanimals/Klorslug/Klorslug_j_south.png sha256=d1ddce7b7c5246b4b6d631abaf91aea262690430b08f11dbed1a80ef36c0a188
PASS authorized successor swanimals/Blarth/Blarth_Swimming_north.png sha256=363f3529d90df692b27fe275f9d0e6ed70fa4847abf671d1f273b445f8470e97
PASS current bytes descend from approved install swanimals/Blarth/Blarth_Swimming_north.png sha256=363f3529d90df692b27fe275f9d0e6ed70fa4847abf671d1f273b445f8470e97
PASS successor production ACCEPT binds current bytes fauna_capped_whole_20261215_RSW_Blarth__Blarth_Swimming_n_whole_20261215_r2/north
PASS current approved bytes preserved src/RimStarWars/SWBestiary/Textures/swanimals/Klorslug/Klorslug_j_north.png sha256=52542d8b55c2b586a8ab8ea89cdc7077b0a1b8348ea464ee3c52ad20cc6ecbc4
PASS Iliss redraw queued as RIMMANDRAKE_REDRAW_THE_ILISS_SOUTH_AND_NORTH_DIAGONAL_VIEWS
PASS Iliss redraw completed at 3630c7877b
PASS Iliss redraw alternatives both have recorded ACCEPT verdicts
PASS Iliss chosen steeper redraw preserved south sha256=f2c859d42b65404cd6ca9c140d660798e337089de390dc4db37326424d019f80
PASS Iliss south is owner's selected A redraw
PASS Iliss chosen steeper redraw preserved north sha256=35409f70f6d090fc6088530c66142225d42899116feba9237a084e4512d71c4b
PASS Iliss north is owner's selected A redraw
GREEN: original five approved installs proven; successors preserved; Iliss queued, completed, selected and installed; no live or bridge action
EXIT 0; EXPECTED 0
```
