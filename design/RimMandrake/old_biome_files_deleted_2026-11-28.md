# The old biome design files deleted on 2026-11-28, and the map back into git

**Item:** `RIMMANDRAKE_DELETE_OLD_BIOME_DESIGN_FILES_HIS_CARD_SAYS_NOW`. **Authority:** the owner's card of 2026-11-28
("What should happen to the old biome files?" → "Delete now"), after his words of 2026-11-18: *"We will need artifacts
that let us deeply see what was chosen, what was lost, and why."* Those artifacts are the 22 choices pages
(`design/concepts/<Biome>/rewrite_choices.md`), each marked `DELETE-READY: yes`. They are not edited by this deletion.

## How to read an old file again

Each row below names the last commit that changed the file. The file is whole at that commit:

```
git show <last commit>:<path>
```

Each biome's files went in one commit whose subject names the biome and its choices page. `git revert <that commit>`
brings that biome's old files back. A file was deleted only when its biome's choices page names it as a source that is
ready to delete. A file that the page holds, or that live work still reads as its only copy, is in "Not deleted, and why".
The four sea designs (Scald, Grey, Twilight, Chill) are not part of this deletion.

Check: `python3 design/RimMandrake/old_biome_files_deleted_2026-11-28_check.py` (each deleted file is absent and present
at its commit; no live file names a deleted path; the choices pages keep their hashes).

## Deleted

| biome | path | last commit | choices page |
|---|---|---|---|
| The Abyss | `design/Jawa/worldbuilding/biomes/abyss.md` | `33596c33a9d4238fbb7868e3d154775648d1bde6` | `design/concepts/Abyss/rewrite_choices.md` |
| The Abyss | `design/Jawa/worldbuilding/biomes/blackcrags_bedazzle_review_2026-09-30.md` | `8245b8fa02ce97649736860561a29224229f4805` | `design/concepts/Abyss/rewrite_choices.md` |
| The Blue Desert | `design/Jawa/worldbuilding/biomes/the_blue_desert.md` | `33596c33a9d4238fbb7868e3d154775648d1bde6` | `design/concepts/BlueDesert/rewrite_choices.md` |
| The Blue Desert | `design/Jawa/worldbuilding/biomes/bluedesert_bedazzle_review_2026-09-28.md` | `e30c70a9e4752c98270a7106fd6b5340a8319b23` | `design/concepts/BlueDesert/rewrite_choices.md` |
| The Blue Desert | `design/Jawa/worldbuilding/creatures/blue_desert_hydrocarbon_life.md` | `73e628e2d085d4fbb131c1d87856a9540b1ff518` | `design/concepts/BlueDesert/rewrite_choices.md` |
| The Cauldron | `design/Jawa/worldbuilding/biomes/cauldron.md` | `a636cfc20030170e012795d107cf875860b4a780` | `design/concepts/Cauldron/rewrite_choices.md` |
| The Cauldron | `design/Jawa/worldbuilding/biomes/cauldron_bedazzle_review_2026-09-28.md` | `be7c5330ca2e235bdc169f7e41e87e1c97b8ec14` | `design/concepts/Cauldron/rewrite_choices.md` |
| The Cauldron | `design/Jawa/worldbuilding/biomes/cauldron_enrichment_audio_visuals_spec_2026-10-02.md` | `f71e534c8738ac70bd9ed4f1b605744a58a6b9f0` | `design/concepts/Cauldron/rewrite_choices.md` |
| The Cauldron | `design/Jawa/worldbuilding/biomes/cauldron_flora_expansion_pitch_2026-10-02.md` | `5ccd028ff9792e040fa702f9cc86279d82c0a52b` | `design/concepts/Cauldron/rewrite_choices.md` |
| The Cauldron | `design/Jawa/worldbuilding/biomes/cauldron_bedazzle_cast_2026-09-28.md` | `5260c469e2c15aa230c74390374ad4b4d82932ba` | `design/concepts/Cauldron/rewrite_choices.md` |
| The Contagion | `design/Jawa/worldbuilding/biomes/the_contagion.md` | `793e1d0f0fadc88178837d8d7f0cfaa1d34c4b5c` | `design/concepts/Contagion/rewrite_choices.md` |
| The Contagion | `design/Jawa/worldbuilding/biomes/contagion_grotesque_cast_2026-09-27.md` | `3bd830b0ec9cb9e050144f74b460fd570cf1f9fc` | `design/concepts/Contagion/rewrite_choices.md` |
| The Cracked Lands | `design/Jawa/worldbuilding/biomes/the_cracked_lands.md` | `610589ad7d6cd0cfb2a82e1dd17d88be6848f617` | `design/concepts/CrackedLands/rewrite_choices.md` |
| The Cracked Lands | `design/Jawa/worldbuilding/biomes/cracked_lands_bedazzle_cast_2026-09-28.md` | `610589ad7d6cd0cfb2a82e1dd17d88be6848f617` | `design/concepts/CrackedLands/rewrite_choices.md` |
| The Cracked Lands | `design/Jawa/worldbuilding/biomes/floodedcanyon_bedazzle_review_2026-09-28.md` | `610589ad7d6cd0cfb2a82e1dd17d88be6848f617` | `design/concepts/CrackedLands/rewrite_choices.md` |
| The Cracked Lands | `design/Jawa/worldbuilding/biomes/cracked_lands_flora_expansion_pitch_2026-10-02.md` | `5ccd028ff9792e040fa702f9cc86279d82c0a52b` | `design/concepts/CrackedLands/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/the_fever_wood.md` | `60785af08f2d8ae5029899546d623fc32e9cd7d2` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/fever_wood_deep_and_mud_2026-09-23.md` | `4f891a6bf032ff68d553178d68b88c89c163dd6a` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/fever_wood_fauna_roster_2026-09-23.md` | `19afed6ce22cadf3d71c638556f57c3313e6622e` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/fever_wood_flora_roster_2026-09-23.md` | `371e531d6ec73fa893640f57f2d9a4b43a0e6d35` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/fever_wood_rm_cast_proposal_2026-09-24.md` | `19afed6ce22cadf3d71c638556f57c3313e6622e` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/fever_wood_syllable_variety_pass_2026-09-24.md` | `0b8b4f973590050293b587a73df481bfba6f7d00` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/feverwood_bedazzle_review_2026-10-02.md` | `7e44ae60eec2421fdb2e7663b90dad49a89677a5` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/kits/fever_wood_kit_spec.md` | `989a6b58cc064818c6690ee5f9ff5d3d2672d107` | `design/concepts/FeverWood/rewrite_choices.md` |
| The Slime | `design/Jawa/worldbuilding/biomes/the_slime.md` | `33596c33a9d4238fbb7868e3d154775648d1bde6` | `design/concepts/GelatinousSlime/rewrite_choices.md` |
| The Slime | `design/Jawa/worldbuilding/biomes/gelatinousslime_bedazzle_review_2026-10-02.md` | `0b8b4f973590050293b587a73df481bfba6f7d00` | `design/concepts/GelatinousSlime/rewrite_choices.md` |
| The Slime | `design/RimMandrake/RM_gelatinous_slime_mod.md` | `2fe7aae28dee1be96be3c25747318ee0eec30563` | `design/concepts/GelatinousSlime/rewrite_choices.md` |
| The Slime | `design/RimMandrake/RM_titanoslime_spec.md` | `2fe7aae28dee1be96be3c25747318ee0eec30563` | `design/concepts/GelatinousSlime/rewrite_choices.md` |
| The Greentide | `design/Jawa/worldbuilding/biomes/the_greentide.md` | `ffdec6052e91bfe5585aac28444a9ee3aaee6c88` | `design/concepts/Greentide/rewrite_choices.md` |
| The Greentide | `design/Jawa/worldbuilding/biomes/greentide_risk_reward_2026-09-22.md` | `13c21437cb3cf707d5b970be6d52eb95d39ed619` | `design/concepts/Greentide/rewrite_choices.md` |
| The Greentide | `design/Jawa/worldbuilding/biomes/greentide_bedazzle_review_2026-10-02.md` | `7456d63af082fe2262e0f40c1856f1a7bae8a4fe` | `design/concepts/Greentide/rewrite_choices.md` |
| The Greentide | `design/Jawa/worldbuilding/biomes/greentide_terror_replacement_design_2026-10-02.md` | `65bd1282ab1299dc2dcf74e4b7887070a341ed24` | `design/concepts/Greentide/rewrite_choices.md` |
| The Greentide | `design/Jawa/worldbuilding/biomes/greentide_terror_replacement_gpt_consult_2026-10-02.md` | `65bd1282ab1299dc2dcf74e4b7887070a341ed24` | `design/concepts/Greentide/rewrite_choices.md` |
| The Greentide | `design/Jawa/worldbuilding/biomes/kits/greentide_kit_spec.md` | `3af9ae68791621feba9adb485d772f1bdd08da18` | `design/concepts/Greentide/rewrite_choices.md` |
| The Lantern Deeps | `design/Jawa/worldbuilding/biomes/the_lantern_deeps.md` | `33596c33a9d4238fbb7868e3d154775648d1bde6` | `design/concepts/LanternDeeps/rewrite_choices.md` |
| The Lantern Deeps | `design/Jawa/worldbuilding/biomes/lanterndeeps_bedazzle_review_2026-10-01.md` | `e4453e7500ab034614603bf848b0fab0308acc60` | `design/concepts/LanternDeeps/rewrite_choices.md` |
| The Lantern Deeps | `design/Jawa/worldbuilding/biomes/lantern_deeps_flora_names.md` | `1c467274dae4fb0da759cf5b65f28670cda420db` | `design/concepts/LanternDeeps/rewrite_choices.md` |
| The Leaning Scrub | `design/Jawa/worldbuilding/biomes/arid_shrubland.md` | `6561c31e8ef5c95bb405b6f42c39bca2a1d4cd03` | `design/concepts/LeaningScrub/rewrite_choices.md` |
| The Leaning Scrub | `design/Jawa/worldbuilding/biomes/leaningscrub_bedazzle_review_2026-09-29.md` | `0e7c93126a401a111988ee23fea548bfeca2c4e1` | `design/concepts/LeaningScrub/rewrite_choices.md` |
| The Leaning Scrub | `design/Jawa/worldbuilding/biomes/leaningscrub_venomvine_forms_pitch_2026-10-03.md` | `3e8cacf1a8ab3929916578d2944a0a8bd1cf5433` | `design/concepts/LeaningScrub/rewrite_choices.md` |
| The Leaning Scrub | `design/Jawa/worldbuilding/biomes/leaningscrub_sweetline_guardian_activation_2026-10-02.md` | `460f0f58484cd74a77e2c08a8767d8669344da8a` | `design/concepts/LeaningScrub/rewrite_choices.md` |
| The Long Shade | `design/Jawa/worldbuilding/biomes/desert.md` | `91164f3c03b72d22ae332fde776059d03d359441` | `design/concepts/LongShade/rewrite_choices.md` |
| The Long Shade | `design/Jawa/worldbuilding/biomes/long_shade_bedazzle_2026-09-27.md` | `8c66e69ea74c5f1e57cc972e4a9d91f36aabb8d2` | `design/concepts/LongShade/rewrite_choices.md` |
| The Long Shade | `design/Jawa/worldbuilding/biomes/longshade_bedazzle_review_2026-09-29.md` | `8245b8fa02ce97649736860561a29224229f4805` | `design/concepts/LongShade/rewrite_choices.md` |
| The Long Shade | `design/Jawa/worldbuilding/biomes/longshade_shade_ideation_2026-09-29.md` | `3af9ae68791621feba9adb485d772f1bdd08da18` | `design/concepts/LongShade/rewrite_choices.md` |
| The Miasma | `design/Jawa/worldbuilding/biomes/the_miasma.md` | `7685daf52c3ec0f01965720e2120aa270ac6fc32` | `design/concepts/Miasma/rewrite_choices.md` |
| The Miasma | `design/Jawa/worldbuilding/biomes/miasma_bedazzle_review_2026-10-02.md` | `7e154a20e34d2797f64a591bd11e45aaaa6a7e70` | `design/concepts/Miasma/rewrite_choices.md` |
| The Miasma | `design/Jawa/worldbuilding/biomes/kits/miasma_kit_spec.md` | `100dc9ff53b5074e3180a2e724d8e95633e3c257` | `design/concepts/Miasma/rewrite_choices.md` |
| The Miasma | `design/Jawa/worldbuilding/biomes/miasma_fauna_roster_2026-09-23.md` | `ce614548f81c2a4dab572a80a942a524b048e00b` | `design/concepts/Miasma/rewrite_choices.md` |
| The Rust Cathedral | `design/Jawa/worldbuilding/biomes/rustcathedral_bedazzle_review_2026-10-02.md` | `7221fbee9eb0f7b8c1f17ba37831da0c8c29fb56` | `design/concepts/RustCathedral/rewrite_choices.md` |
| The Rust Cathedral | `design/Jawa/worldbuilding/biomes/kits/rust_cathedral_kit_spec.md` | `fcddcfb4b32696d0e03ad978f7bf1a4961fdb8cc` | `design/concepts/RustCathedral/rewrite_choices.md` |
| The Rust Cathedral | `design/Jawa/worldbuilding/biomes/rustcathedral_mining_droid_hooks_2026-10-02.md` | `7dccfce9ab6fd7c7a15a32848a08a6834b2356e7` | `design/concepts/RustCathedral/rewrite_choices.md` |
| The Sleeping Ice | `design/Jawa/worldbuilding/biomes/sleeping_ice.md` | `33596c33a9d4238fbb7868e3d154775648d1bde6` | `design/concepts/SleepingIce/rewrite_choices.md` |
| The Sleeping Ice | `design/Jawa/worldbuilding/biomes/nightsideice_bedazzle_review_2026-10-01.md` | `7d97b2c88bf4b9d145e75ead4ed69ce266ae9cf3` | `design/concepts/SleepingIce/rewrite_choices.md` |
| The Stillsand | `design/Jawa/worldbuilding/biomes/dune_sea.md` | `c3cd8262c7fb17a41824df959d673ea50d5d0334` | `design/concepts/Stillsand/rewrite_choices.md` |
| The Stillsand | `design/Jawa/worldbuilding/biomes/deep_desert.md` | `4ee2ccfb112989bbbcf8f1538d373177c94a6194` | `design/concepts/Stillsand/rewrite_choices.md` |
| The Stillsand | `design/Jawa/worldbuilding/biomes/stillsand_bedazzle_2026-09-27.md` | `c3cd8262c7fb17a41824df959d673ea50d5d0334` | `design/concepts/Stillsand/rewrite_choices.md` |
| The Stillsand | `design/Jawa/worldbuilding/biomes/stillsand_bedazzle_review_2026-09-29.md` | `8245b8fa02ce97649736860561a29224229f4805` | `design/concepts/Stillsand/rewrite_choices.md` |
| The Stillsand | `design/Jawa/worldbuilding/biomes/stillsand_turn3_development_2026-09-30.md` | `e148e8c31e2e2208ceffb8b4654eb23eb9d72e90` | `design/concepts/Stillsand/rewrite_choices.md` |
| The Stillsand | `design/Jawa/worldbuilding/biomes/stillsand_roster_fillout_2026-09-27.md` | `2435cb0eb506b2a37b0b297cc216df4aeff372c4` | `design/concepts/Stillsand/rewrite_choices.md` |
| The Forge | `design/Jawa/worldbuilding/biomes/the_forge.md` | `78ff5eefeee45d8e6dbcaf746ba9466d407b3821` | `design/concepts/TheForge/rewrite_choices.md` |
| The Forge | `design/Jawa/worldbuilding/biomes/forge_bedazzle_review_2026-09-28.md` | `ffcc004668eba37aab5017c34db6fdb00572f56d` | `design/concepts/TheForge/rewrite_choices.md` |
| The Rot | `design/Jawa/worldbuilding/biomes/the_rot.md` | `33596c33a9d4238fbb7868e3d154775648d1bde6` | `design/concepts/TheRot/rewrite_choices.md` |
| The Rot | `design/Jawa/worldbuilding/biomes/rot_bedazzle_review_2026-10-02.md` | `89f703ba674060929b741c41c1c294026f9f66da` | `design/concepts/TheRot/rewrite_choices.md` |
| The Rot | `design/Jawa/worldbuilding/biomes/rot_new_marks_redo_2026-10-02.md` | `785a778a6906263a4fac7ee6c0d3ba4c2af8a63f` | `design/concepts/TheRot/rewrite_choices.md` |
| The Rot | `design/Jawa/worldbuilding/biomes/rot_rm_cast_proposal_2026-09-24.md` | `9bbd3efb80c3d56d0bab333a54b388b36d54414c` | `design/concepts/TheRot/rewrite_choices.md` |
| The Sump | `design/Jawa/worldbuilding/biomes/the_sump.md` | `4d449ccd4a0b6613f7b54f554c16795f89fd06ee` | `design/concepts/TheSump/rewrite_choices.md` |
| The Sump | `design/Jawa/worldbuilding/biomes/sump_bedazzle_review_2026-10-01.md` | `c2b72f3b2c8847ee18ec549e4f971fe7b1f850c0` | `design/concepts/TheSump/rewrite_choices.md` |
| The Sump | `design/Jawa/worldbuilding/biomes/sump_noothelm_b_plant_2026-10-10.md` | `b6748dd71df0fb9070ed6a6fd4de9d1eced2e0b3` | `design/concepts/TheSump/rewrite_choices.md` |
| The Sump | `design/Jawa/worldbuilding/biomes/kits/sump_kit_spec.md` | `6cd7130ae754b930d022a357793c6437a8dc7222` | `design/concepts/TheSump/rewrite_choices.md` |
| Warscar | `design/Jawa/worldbuilding/biomes/the_scarlands.md` | `14360ae22fab11cfa46d44bf5e30b3030ad67e86` | `design/concepts/Warscar/rewrite_choices.md` |
| Warscar | `design/Jawa/worldbuilding/biomes/warscar_bedazzle_review_2026-09-30.md` | `0b8b4f973590050293b587a73df481bfba6f7d00` | `design/concepts/Warscar/rewrite_choices.md` |
| Warscar | `design/Jawa/worldbuilding/biomes/kits/scarlands_kit_spec.md` | `2fec544ab4e53730e520a40af2227dabe71fef34` | `design/concepts/Warscar/rewrite_choices.md` |
| The Wastes | `design/Jawa/worldbuilding/biomes/wastes.md` | `33596c33a9d4238fbb7868e3d154775648d1bde6` | `design/concepts/Wastes/rewrite_choices.md` |
| The Webwork | `design/Jawa/worldbuilding/biomes/the_webwork.md` | `9aff38c59ae82de50d59248ac41034274fd46a50` | `design/concepts/Webwork/rewrite_choices.md` |
| The Webwork | `design/Jawa/worldbuilding/biomes/webwork_fauna_roster_2026-09-23.md` | `3bd830b0ec9cb9e050144f74b460fd570cf1f9fc` | `design/concepts/Webwork/rewrite_choices.md` |
| The Webwork | `design/Jawa/worldbuilding/biomes/webwork_bedazzle_review_2026-10-02.md` | `7456d63af082fe2262e0f40c1856f1a7bae8a4fe` | `design/concepts/Webwork/rewrite_choices.md` |
| The Webwork | `design/Jawa/worldbuilding/biomes/kits/webwork_kit_spec.md` | `9aff38c59ae82de50d59248ac41034274fd46a50` | `design/concepts/Webwork/rewrite_choices.md` |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/weeping_stones.md` | `da8498d6e9b2a0d002082b361ab652eec41a58ce` | `design/concepts/WeepingStones/rewrite_choices.md` |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/weeping_stones_shine_options_2026-09-24.md` | `e32a00588e6f09a681042f4c97ba475788662e4f` | `design/concepts/WeepingStones/rewrite_choices.md` |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/weepingstones_bedazzle_review_2026-10-02.md` | `7887dd7f80ac26cb735e4ec003c46a6297f2638c` | `design/concepts/WeepingStones/rewrite_choices.md` |

## Carried before deletion

A choices page said that these sections had no other home. They were copied verbatim before the file went.

| biome | from | section | carried into |
|---|---|---|---|
| The Blue Desert | `design/Jawa/worldbuilding/creatures/blue_desert_hydrocarbon_life.md` | 1. Engine facts | `design/concepts/BlueDesert/old_text_carried_2026-11-28.md` |
| The Stillsand | `design/Jawa/worldbuilding/biomes/deep_desert.md` | §6 (its ban 5 holds the sarlacc carve-out for held water) | `design/concepts/Stillsand/old_text_carried_2026-11-28.md` |
| The Forge | `design/Jawa/worldbuilding/biomes/the_forge.md` | 6. Never true | `design/concepts/TheForge/old_text_carried_2026-11-28.md` |
| The Forge | `design/Jawa/worldbuilding/biomes/the_forge.md` | 8. Inhabited objects | `design/concepts/TheForge/old_text_carried_2026-11-28.md` |
| The Rot | `design/Jawa/worldbuilding/biomes/the_rot.md` | 7b. Raided from the Fungal Forest | `design/concepts/TheRot/old_text_carried_2026-11-28.md` |
| The Sump | `design/Jawa/worldbuilding/biomes/sump_bedazzle_review_2026-10-01.md` | 6. The tar offerings | `design/concepts/TheSump/old_text_carried_2026-11-28.md` |
| The Sump | `design/Jawa/worldbuilding/biomes/sump_bedazzle_review_2026-10-01.md` | 9. Turns 2 and 3 ruled | `design/concepts/TheSump/old_text_carried_2026-11-28.md` |
| Warscar | `design/Jawa/worldbuilding/biomes/the_scarlands.md` | §GM | `design/concepts/Warscar/old_text_carried_2026-11-28.md` |
| The Wastes | `design/Jawa/worldbuilding/biomes/wastes.md` | 8. Inhabited objects | `design/concepts/Wastes/old_text_carried_2026-11-28.md` |
| The Wastes | `design/Jawa/worldbuilding/biomes/wastes.md` | 10. Campaign hooks | `design/concepts/Wastes/old_text_carried_2026-11-28.md` |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/weeping_stones.md` | 12. Faction expressions | `design/concepts/WeepingStones/old_text_carried_2026-11-28.md` |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/weeping_stones.md` | the claim law (in §4) | `design/concepts/WeepingStones/old_text_carried_2026-11-28.md` |

## Not deleted, and why

Each file below is named by its biome's choices page as a source, but stays. The reason is the page's own hold, or live
work that still reads the file as its only copy (step 2 of the brief).

| biome | path | why it stays |
|---|---|---|
| The Abyss | `design/Jawa/worldbuilding/biomes/abyss_cast_bible_2026-10-01.md` | the page holds it until 0.2.0: only specification of Lightfall's brood, the wreck and the lore drafts |
| The Abyss | `design/Jawa/worldbuilding/biomes/abyss_free_cryptid_2026-10-01.md` | the page holds it until 0.2.0: only specification of the cryptid |
| The Abyss | `design/Jawa/worldbuilding/biomes/rosters/abyss.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Blue Desert | `design/Jawa/worldbuilding/biomes/bluedesert_bedazzle_cast_2026-09-28.md` | the page says the art pipeline's brief in this file must move to the art ledger or the art seat's folder first; not moved (five art subjects) |
| The Blue Desert | `design/Jawa/worldbuilding/biomes/bluedesert_carbon_garden_2026-09-30.md` | the page says the art pipeline's brief in this file must move to the art ledger or the art seat's folder first; not moved (plant art briefs) |
| The Blue Desert | `design/Jawa/worldbuilding/biomes/bluedesert_flora_expansion_pitch_2026-10-02.md` | the page says the art pipeline's brief in this file must move to the art ledger or the art seat's folder first; not moved (plant art briefs) |
| The Blue Desert | `design/Jawa/worldbuilding/biomes/rosters/the_blue_desert.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Cauldron | `design/Jawa/worldbuilding/biomes/cauldron_trunk_deposits_design_2026-11-02.md` | the page holds it until the trunk coat is built or dropped: its only specification |
| The Cauldron | `design/Jawa/worldbuilding/biomes/rosters/cauldron.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Contagion | `design/Jawa/worldbuilding/biomes/contagion_grown_limbs_2026-09-30.md` | the page holds it until 0.2.0: only build specification of its feature |
| The Contagion | `design/Jawa/worldbuilding/biomes/contagion_rawshade_2026-11-02.md` | the page holds it until 0.2.0: only build specification of the Rawshade |
| The Contagion | `design/Jawa/worldbuilding/biomes/contagion_rawshade_2026-11-02.judge.md` | held with the Rawshade design |
| The Contagion | `design/Jawa/worldbuilding/biomes/rosters/the_contagion.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Cracked Lands | `design/Jawa/worldbuilding/biomes/rosters/the_cracked_lands.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Fever Wood | `design/Jawa/worldbuilding/biomes/rosters/the_fever_wood.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Slime | `design/Jawa/worldbuilding/biomes/the_slime_gene_lists.md` | the page says move, do not delete (the accepted gene lists); no archive home is named, so it stays where it is |
| The Slime | `design/Jawa/worldbuilding/biomes/rosters/the_slime.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Greentide | `design/Jawa/worldbuilding/biomes/greentide_tree_roster_2026-09-22.md` | the page says the art pipeline's brief in this file must move to the art ledger or the art seat's folder first; not moved (the flora roster's 22 rows are the silhouette brief) |
| The Greentide | `design/Jawa/worldbuilding/biomes/greatbole_atmosphere_crossovers_design_2026-10-02.md` | the page holds it: only specification of the living tower |
| The Greentide | `design/Jawa/worldbuilding/biomes/kits/greatbole_harvest_spec.md` | the page holds it: only specification of the living tower's harvest |
| The Greentide | `design/Jawa/worldbuilding/biomes/rosters/the_greentide.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Lantern Deeps | `design/Jawa/worldbuilding/biomes/rosters/lantern_deeps_repopulation_proposals.md` | the page holds it until the 0.2.0 animals are built: their only full specification |
| The Lantern Deeps | `design/validation_walks/RimUtinni/LanternDeeps.md` | the page names it as his to call, not as a source to delete |
| The Lantern Deeps | `design/Jawa/worldbuilding/biomes/rosters/the_lantern_deeps.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Leaning Scrub | `design/Jawa/worldbuilding/biomes/leaningscrub_bedazzle_cast_2026-09-29.md` | the page holds it until its art is installed and judged: the art pipeline's only brief |
| The Leaning Scrub | `design/Jawa/worldbuilding/biomes/leaningscrub_sweetline_name_register_2026-10-03.md` | the page holds it until its art is installed and judged |
| The Leaning Scrub | `design/Jawa/worldbuilding/biomes/sweetline_guardian_spec.md` | the page holds it until its rates and placement rules are confirmed in source |
| The Long Shade | `design/Jawa/worldbuilding/biomes/longshade_bedazzle_cast_2026-09-29.md` | the page holds it: the art pipeline's brief |
| The Miasma | `design/Jawa/worldbuilding/biomes/miasma_flora_roster_2026-09-23.md` | the page holds it: the only art brief for the plants |
| The Rust Cathedral | `design/Jawa/worldbuilding/biomes/the_rust_cathedral.md` | the page holds it: its §GM is the only home of plot canon |
| The Rust Cathedral | `design/Jawa/worldbuilding/biomes/the_rust_cathedral_SCALD_HISTORY_amendment_draft.md` | the page holds it: its parts B and C are edits owed to two other documents |
| The Sleeping Ice | `design/Jawa/worldbuilding/biomes/nightside_ice_roster_draft_2026-10-05.md` | the page says the life draft's art briefs for saallen, oolm, neshkoll and the ice-kept dead are the only briefs and should move to the art ledger or stay until that art is ruled; not moved |
| The Sleeping Ice | `design/Jawa/worldbuilding/biomes/rosters/sleeping_ice.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Stillsand | `design/Jawa/worldbuilding/biomes/stillsand_bedazzle_cast_2026-09-30.md` | the page holds it until the art is wired: the commission record for its art jobs |
| The Stillsand | `design/Jawa/worldbuilding/biomes/rosters/dune_sea_deep_desert.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Forge | `design/Jawa/worldbuilding/biomes/forge_bedazzle_cast_2026-09-29.md` | the page holds it: the art commission's only brief |
| The Forge | `design/Jawa/worldbuilding/biomes/kits/forge_kit_spec.md` | the page holds it: engine mapping for six built mechanics |
| The Forge | `design/Jawa/worldbuilding/biomes/rosters/the_forge.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Rot | `design/RimMandrake/rot_northstar_bars_draft_2026-10-22.md` | a bar list that live work uses: `src/RimMandrake/TheRot/validation.py` derives bar 1's live threshold from it and names it in its rows (step 2) |
| The Rot | `design/Jawa/worldbuilding/biomes/rot_flora_fauna_names.md` | the page holds it: the naming record |
| The Rot | `design/Jawa/worldbuilding/biomes/rot_regen_briefs.json` | the page holds it: the art record |
| The Rot | `design/Jawa/worldbuilding/biomes/kits/rot_kit_spec.md` | the page holds it: engine mapping for nine mechanics and his six cards |
| The Rot | `design/Jawa/worldbuilding/biomes/rosters/the_rot.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Sump | `design/Jawa/worldbuilding/biomes/sump_fauna_roster_2026-09-24.md` | the page says the art pipeline's brief in this file must move to the art ledger or the art seat's folder first; not moved (the silhouette brief) |
| The Sump | `design/Jawa/worldbuilding/biomes/sump_flora_roster_2026-09-24.md` | the page says the art pipeline's brief in this file must move to the art ledger or the art seat's folder first; not moved (the silhouette brief) |
| The Sump | `design/Jawa/worldbuilding/biomes/rosters/the_sump.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| Warscar | `design/Jawa/worldbuilding/biomes/warscar_turn3_development_2026-09-30.md` | the page says it is the build reference for ten mechanics and its rows must move to where the build seat reads first; not moved |
| Warscar | `design/Jawa/worldbuilding/biomes/warscar_bedazzle_cast_2026-09-30.md` | the page holds it: only copy of the deserter histories and pilgrim rungs |
| Warscar | `design/Jawa/worldbuilding/biomes/rosters/the_scarlands.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Wastes | `design/Jawa/worldbuilding/biomes/wasteland_survivor_cast_2026-09-28.md` | the page holds it until its art is installed: the art commission and name map |
| The Wastes | `design/Jawa/worldbuilding/biomes/rosters/wastes.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Webwork | `design/Jawa/worldbuilding/biomes/webwork_flora_roster_2026-09-23.md` | the page says the art pipeline's brief in this file must move to the art ledger or the art seat's folder first; not moved (the silhouette brief) |
| The Webwork | `design/Jawa/worldbuilding/biomes/webwork_egg_blackmarket_2026-09-24.md` | the page holds it: only specification of the egg trade |
| The Webwork | `design/Jawa/worldbuilding/biomes/webwork_owner_and_nest_2026-09-23.md` | the page holds its sections 3 and 4: only specification of the nest |
| The Webwork | `design/Jawa/worldbuilding/biomes/rosters/the_webwork.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/weeping_stones_fauna_roster_2026-09-24.md` | the page deletes it only once its rows have moved to where the art seat reads; not moved |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/weeping_stones_stocked_pool_2026-09-24.md` | the page holds it: only specification of the pen and the cuisine hooks |
| The Weeping Stones | `design/Jawa/worldbuilding/biomes/rosters/weeping_stones.json` | part of the shared roster data set `design/Jawa/worldbuilding/biomes/rosters/`: `rosters/_validate.py`, `rosters/_consolidate.py` (it derives `_global.json` from every per-biome roster), about twenty generators under `design/Jawa/` and `src/RimMandrake/Utils/biome_wildbiomes_evictions.py` read every roster file; a partial set changes their output silently (a def table, step 2) |

## Choices page hashes, measured before the deletion

| page | sha256 |
|---|---|
| `design/concepts/Abyss/rewrite_choices.md` | `37580a9dffd38b116db233e55fdcf4b6662f52eca1b021b33916cc753177658d` |
| `design/concepts/BlueDesert/rewrite_choices.md` | `e3b7467c96081c866e93e2f302ba71d4d85b67e1d9c8843b8fe65b4b0d332ae7` |
| `design/concepts/Cauldron/rewrite_choices.md` | `d8b673c59c3fee81dcbe37be1711c06a1a5f019323b6ebd087b0484f6d40f5c7` |
| `design/concepts/Contagion/rewrite_choices.md` | `b22f006f3b4bec7220c99e028bf616e3f80bbed6a02e0237901229fedeb122c1` |
| `design/concepts/CrackedLands/rewrite_choices.md` | `fa914eeaa9750286484fe7030209f97536c414f1cc7dc776c403af7124798cd9` |
| `design/concepts/FeverWood/rewrite_choices.md` | `2e511ac52e6a2365c3ae7517d983aeb197da768340e2ee7273df54dfdf165780` |
| `design/concepts/GelatinousSlime/rewrite_choices.md` | `23c036c8de2a3a1a21c689336bcf2ea953bacb953d777fee8a6b29a37a8f20a1` |
| `design/concepts/Greentide/rewrite_choices.md` | `708c35bde04aed96efce86b0033b042fb9396a7887bfba4c7d0290fc5f36debe` |
| `design/concepts/LanternDeeps/rewrite_choices.md` | `8f3722b5decdb079fc8f6abafd66462b3e585ee26099eaa01df7a453f8507c47` |
| `design/concepts/LeaningScrub/rewrite_choices.md` | `5bce563b9aae77734224968df8a89a0be3eb27eebc8e2b4b7ff9a9523b374e54` |
| `design/concepts/LongShade/rewrite_choices.md` | `7a004d6837e1c5773b234b5a040589a7632586511b42c30bff0b99f4f31b4af5` |
| `design/concepts/Miasma/rewrite_choices.md` | `d5ed0f641b9830a54af2b06b6924553479fab9adb089285e16e143b21f5647eb` |
| `design/concepts/RustCathedral/rewrite_choices.md` | `ab7e1da07996f03663c6820376b45f770a052666a321d9e0a206540fe7fddb0b` |
| `design/concepts/SleepingIce/rewrite_choices.md` | `f093985f08e39075a22265a7a480c2a29a5251a72b5fbd51c847f369efec7d54` |
| `design/concepts/Stillsand/rewrite_choices.md` | `2afee2152b553ce253fbefea353209a3b322630ae2549f0eeb13db3473156ec6` |
| `design/concepts/TheForge/rewrite_choices.md` | `7184b70a2873b5ab91ea7b2c0862ffca943870ece3f1478a868246390837466c` |
| `design/concepts/TheRot/rewrite_choices.md` | `95fd320e0672ee022ddf1f22c00e8ec6eb9962337c96b5bfb996fce97165c190` |
| `design/concepts/TheSump/rewrite_choices.md` | `f927e25ee797e0b1d183049e869426d020930d3dc5b0b075bf57d20548708591` |
| `design/concepts/Warscar/rewrite_choices.md` | `16250cd568ebf7a7229d3d4d76866e5183ab111ac775d0f01837758d65d388ab` |
| `design/concepts/Wastes/rewrite_choices.md` | `cbf250364e3e2af255a18705f852fb70fbec917dc6929640588946e01e764575` |
| `design/concepts/Webwork/rewrite_choices.md` | `3916576fc3f52f1cb7eb8c0d9ccdaf36c0060059d38544a129d2d2577608bd75` |
| `design/concepts/WeepingStones/rewrite_choices.md` | `382e779909c16caf8765ec5b80b6ed56fbf1319d0e3fcc530b2acde2941cf95d` |

## References to the deleted paths

After the deletions, a search for each deleted file name (alone or with any directory prefix) found about 1,340 tracked
files. They were handled in four ways.

- **Repointed (227 live files, design docs, data and tools).** Each reference now names the biome's choices page,
  with the old file's kind and the date it went, for example `design/concepts/TheForge/rewrite_choices.md` (old Forge
  sheet; deleted 2026-11-28; §6 and §8 kept verbatim in `design/concepts/TheForge/old_text_carried_2026-11-28.md`).
  A section number after the reference is a section of the old file. `design/RimMandrake/biome_rulings.md` names
  `design/concepts/Cauldron/design.md` as RM_Cauldron's design. Where a sentence gives the old file a role now (the
  biome's sheet, what it owns or carries), the reference names the biome's `design/concepts/<Biome>/design.md`
  instead. Where a sentence is about the old file's own name, the old name stays, marked as deleted. `design/INDEX.md`
  is made only by its own tool (`src/RimMandrake/Utils/doc_roster.py --write`).
- **Two tools read a deleted file, and were repaired, test first.** `src/RimMandrake/Utils/rimbench/mapgen_v0.py
  --selftest` read the Deep Desert sheet: it now reads that sheet from git at its last commit (red after the deletion,
  5/5 after the repair). `src/RimMandrake/Cauldron/selftest_cauldron_trunk_deposits.py` checked that the trunk-deposits
  design's cites resolve: the design now cites the Cauldron's choices page, and the selftest and its mutant sweep
  (`mutants_cauldron_trunk_deposits.sh`, every mutant red) check that page.
- **Records, left as written.** Closed items, handoffs, history files, lessons, the ledger, conversation transcripts,
  run records (cleanse runs, the Designer's codex runs, exam and blind runs, audits, previous versions, the round-two art review deck) and the choices
  pages themselves. A path in a record was true when it was written; this page maps it to its commit. The list of
  record kinds is `RECORD_KINDS` in the check.
- **Open items.** Item prose is written only through rimflow, so each open item whose prose names a deleted file has
  a note that names this page and the biome's new design.
- **Mod source, not edited (408 files).** C#, defs, patches and mod scripts under `src/` name the old files in
  comments. A `.cs` edit needs a rebuild of the mod, and the biome mods are held; a def or script edit re-opens the
  checks that read the file. So these comments are repaired when the mod next changes the file. `python3
  design/RimMandrake/old_biome_files_deleted_2026-11-28_check.py --list` lists them.

| mod source folder | files |
|---|---|
| `src/RimMandrake/EnvironmentalHazards/` | 67 |
| `src/RimUtinni/UtinniPatches/` | 41 |
| `src/RimMandrake/Stillsand/` | 29 |
| `src/RimMandrake/CreatureBehaviors/` | 28 |
| `src/RimMandrake/FeverWood/` | 27 |
| `src/RimMandrake/Miasma/` | 21 |
| `src/RimMandrake/LanternDeeps/` | 19 |
| `src/RimMandrake/LongShade/` | 17 |
| `src/RimStarWars/SWBestiary/` | 15 |
| `src/RimMandrake/TheSump/` | 15 |
| `src/RimMandrake/GelatinousSlime/` | 11 |
| `src/RimMandrake/Contagion/` | 11 |
| `src/RimMandrake/LeaningScrub/` | 10 |
| `src/RimMandrake/BlueDesert/` | 10 |
| `src/RimMandrake/TheRot/` | 8 |
| `src/RimMandrake/Greentide/` | 8 |
| `src/RimMandrake/CrackedLands/` | 8 |
| `src/RimMandrake/Warcasket/` | 7 |
| `src/RimUtinni/StructureInjectionsRUT/` | 6 |
| `src/RimMandrake/Webwork/` | 6 |
| `src/RimMandrake/Wastes/` | 6 |
| `src/RimMandrake/SleepingIce/` | 6 |
| `src/RimMandrake/Cauldron/` | 5 |
| `src/RimUtinni/FungalSoilTrade/` | 3 |
| `src/RimStarWars/Sarlacc/` | 3 |
| `src/RimMandrake/TheForge/` | 3 |
| `src/RimUtinni/WasteRun/` | 2 |
| `src/RimUtinni/ScarlandsLadder/` | 2 |
| `src/RimMandrake/TerminalBiomes/` | 2 |
| `src/RimMandrake/ExplosiveGrowth/` | 2 |
| `src/RimMandrake/Abyss/` | 2 |
| `src/RimStarWars/StructureInjectionsSW/` | 1 |
| `src/RimStarWars/Shokk/` | 1 |
| `src/RimMandrake/WeepingStones/` | 1 |
| `src/RimMandrake/Watchers/` | 1 |
| `src/RimMandrake/Scarlands/` | 1 |
| `src/RimMandrake/RimProperty/` | 1 |
| `src/RimMandrake/HugeThings/` | 1 |
| `src/RimMandrake/FlowWorks/` | 1 |

