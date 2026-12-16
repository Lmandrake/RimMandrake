# Abyssal colo: accepted south enlargement

Item: RIMMANDRAKE_APPLY_HIS_WIDEN_ANSWER_FOR_THE_ABYSSAL_COLO_ROW.
Authority: the item's OWNER event records “Accept the Abyssal colo”; the item identifies W for original row 1 on prepared page 01. Presentation: infrastructure/state/evidence/2026-12-15-narrow-back-prereview/report.md. The prepared packet and page metadata agree on RM_AbyssalColo, texture AbyssalColo, south, factor 1.22.

Current origin/main was fetched before acting. At ae98742c84da66d7d93f7323ba9664fe55a09e1f the selected south file still had its recorded base bytes. The accepted candidate was retrieved from Archmagi and its full digest verified. No generation or resizing was performed.

- Slot: src/RimStarWars/SWBestiary/Textures/Things/Pawn/Animal/SeaBeasts/AbyssalColo/AbyssalColo_south.png.
- Before: e63e48c4a5a7385f272650d6a48f67de5ef17e014f0246d3173c7994211aa58f.
- Accepted and installed: fd403e09814a5deda4033cd83468237b154dc2c7a419a512a70cb221d707878f.
- Installer: python3 src/RimMandrake/Utils/art/art.py install RimStarWars/SWBestiary Textures/Things/Pawn/Animal/SeaBeasts/AbyssalColo/AbyssalColo_south.png --file <verified candidate> --owner-said 'Accept the Abyssal colo' --why <item and scope>.
- Installer result: installed; old_protected true. Owner keep: 49a3a61e98ec61a01273. Live event: 23928c3d62aa44bc855c.

The acceptance check failed before the install: the old south bytes remained, with no new install or answer event. The unchanged-texture check passed before and after. After installing, all four checks passed: exact accepted south bytes; no other changed texture; one live install from the recorded base to the accepted digest at the selected slot; one owner keep carrying the exact words and accepted digest. `art.py guard worktree <slot>` printed `art guard: 0 unledgered texture change(s)`.

The answer map contains only row 1. The old apply helper was not run. No other row received an answer or redraw commission. No code, defs, drawSize, game deployment, game state, or bridge changed. The install's existing freshness hook marked the old review sheet stale.

Evidence outside the checkout:

- /home/mandrake/rm/runs/conductor_jobs/953c3e5b9fce4ebeab018b276046c03a/answered_map.json
- /home/mandrake/rm/runs/conductor_jobs/953c3e5b9fce4ebeab018b276046c03a/baseline.json
- /home/mandrake/rm/runs/conductor_jobs/953c3e5b9fce4ebeab018b276046c03a/check_apply.py
- /home/mandrake/rm/runs/conductor_jobs/953c3e5b9fce4ebeab018b276046c03a/red.txt
- /home/mandrake/rm/runs/conductor_jobs/953c3e5b9fce4ebeab018b276046c03a/green.txt

Reproduce from this checkout: `python3 /home/mandrake/rm/runs/conductor_jobs/953c3e5b9fce4ebeab018b276046c03a/check_apply.py`.
The check compares tracked texture changes against the pre-install commit and reads the art events appended by this job. It does not measure a live game or deployed texture resolution. The item calls for an offline application of the explicit answer; no live outcome is claimed.

Pipeline gap: the owner's accepted answer had not been applied. This direct unit installs the exact selected candidate and records its owner authority.
