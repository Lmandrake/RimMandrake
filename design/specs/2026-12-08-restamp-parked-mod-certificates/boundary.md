# Parked advancing mods restamp stale certificates and replay applicable red proofs without tokens

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`decide_off_cert_rerun`, `cert_rerun_decide`, `red_seen_replay_key`, `rerun_key`, `cert_rerun_worker`, `gather`, `_tick`), `src/RimMandrake/rimflow/judge_certificate.py` (`patch_applies`, `replayable_red_seen`, `replay_red_seen`, `test_reads_media`, `media_reading_tests`, `clone_without_media`, `clone_media_refusal`, `run_offline`, `_certify`), `src/RimMandrake/rimflow/maturation.py` (`red-seen --replay`), `src/RimMandrake/rimflow/control.py` (`cert_rerun_passes`, `run_passes`).
Tests: `src/RimMandrake/rimflow/selftest_restamp_parked_certs.py` (and acceptance cases in `src/RimMandrake/rimflow/selftest_maturation_dispatch.py`).
Item: `RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS`.

When an advancing mod is parked under `pipe off <Mod>`, pipeline-only or other-mod edits stale its `test_table.json` stamps. A shared-test edit also voids `red_seen.json` proofs whose stored planted fault still applies. Before this change, `_tick` never decided a mod under `pipe off <Mod>`, `control.admit` refused `cert_rerun` on `mod:<Mod>`, no step replayed stored `red_seen` patches, and a slim clone without media let art deciders fail instead of refusing before running.

## ACCEPTS

- **an-advancing-mod-under-off.** A mod on `mod_pipeline.advancing` whose hold row in `mod_owner_hold.load()` carries `control=True` and not `unreadable`, with a readable `design/concepts/<Mod>/version/test_table.json`.
- **a-stored-red-seen-entry.** An entry in `design/concepts/<Mod>/version/evidence/red_seen.json` with a non-empty unified diff in `patch` and non-zero `rc`.
- **a-clone-shape.** A repo checkout read by `scratch_clone.is_slim` or `.git/info/sparse-checkout` with `core.sparseCheckout=true` excluding media extensions.

## DOES NOT SURVIVE

- **a-stored-patch-that-no-longer-turns-the-test-red.** A stored patch may apply cleanly while the test stays green. The replay then records nothing and does not loop on the same build key; an active mod falls through to the red-proof owner, while an OFF mod waits without spending tokens.
- **a-test-reading-media-through-an-indirect-module.** Media detection scans declared `reads`, the test `file`, and the test script text for `Textures`, `Sounds`, and media extensions. A test that reads textures only inside an unlisted imported helper is not detected unless the helper or `Textures` is declared.

## PROMISES

- **off-mod-stale-certificate-reruns-once-per-build.** An advancing mod switched OFF (`pipe off <Mod>`) whose certificate refuses only `ran_on_this_build` gets one zero-token `cert_rerun` launch, and a second tick on the same build key gets none and queues no form repair. The launch passes the pipeline pause gate of `_tick`, because `pipeline_pause.state` reads the mod's own `pipe off <Mod>` switch as that mod's pause; a pause of everything still withholds it (the selftest reads the real pause from its control store, not a stub).
- **red-seen-stored-patch-replays-when-applicable.** A `red_seen` refusal whose stored patch in `version/evidence/red_seen.json` passes `git apply --check` gets one zero-token replay. The zero-token replay runs on an advancing mod under OFF and ahead of a token-spending launch on an active mod. A refusal with no stored patch or a patch that does not apply gets no replay.
- **owner-hold-and-broad-stops-still-block-rerun.** A mod under an owner hold (`HELD BY OWNER`), a mod under `pipe off all`, a mod under `pipe off family:cert_rerun`, and a non-advancing mod get no `cert_rerun` launch; `control.admit` admits `family: cert_rerun` past a control `pipe off <Mod>` and refuses it on an owner hold, `all` off, or `family:cert_rerun` off.
- **replay-red-seen-reproves-and-worker-publishes-evidence.** `judge_certificate.replay_red_seen` applies an applicable stored patch, proves the test fails, restores the tree, and updates `version/evidence/red_seen.json`; `cert_rerun_worker` runs `red-seen --replay` when `red_seen` refusals remain and publishes `version/evidence/red_seen.json` by explicit path.
- **rerun-refuses-slim-clone-when-deciders-read-media.** Both `cert_rerun_worker` and `judge_certificate.run_offline` refuse a slim clone (no media) for a mod whose deciders read media without stamping FAIL, while allowing a full clone or a mod whose deciders read no media.

## Offline simulation

Yes: `selftest_restamp_parked_certs.py` and `selftest_maturation_dispatch.py --off-cert-rerun` construct temp repos, isolated control stores, fake slim sparse-checkout markers, stored `red_seen.json` patches, and fake runners, driving `_tick`, `decide`, `control.admit`, `cert_rerun_worker`, `run_offline`, and `replay_red_seen` with zero tokens, zero games, and zero network calls.

Later lists beside this page: `polish.md` (none yet) and `next_version.md` (none yet).
