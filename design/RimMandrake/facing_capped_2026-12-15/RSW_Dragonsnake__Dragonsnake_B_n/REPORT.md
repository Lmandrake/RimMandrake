# Dragonsnake B candidate

Generated one new east master and separate south/north derivatives with built-in image_gen. Three 1254×1254 transparent raw renders are copied here; final `east.png`, `south.png`, and `north.png` are 512×512 for adult drawSize 4.0. Exact prompts are in `generation_prompts.json`; hashes and measurements are in `CANDIDATE.json`.

All three final files have real RGBA transparency, clear corners, low fringe/mid-alpha fractions, and different SHA-256 hashes. Final alpha maxima are 254 (near-opaque bodies, predominantly 252–253); an initial custom exact-255 assertion was corrected to the existing audit’s solid-alpha >=224 criterion without changing pixels. East passes the installed-reference validator with a fringe warning. South/north reject against installed silhouette geometry, which differs materially from this newly foreshortened set. The offline facing audit flags 75.0% major-axis spread (east long profile versus compact front/rear); anchor drift is 0.2%, and palette/alpha checks do not flag. Ground-camera scale lint flags north height/E = 1.716 against its upper band 1.395. South height/E = 1.112. No size waiver or successful judgement is claimed.

Inspected `validation/facings_preview.png` at 128 and 32 px/cell. South faces the viewer; north has no visible face or eyes. North still exposes considerable dorsal length and may retain too high a rear camera. Its projection/height remains the main unresolved concern. No further drawing was attempted after this complete single candidate set. Parent independent art_eval review is still required.

No installation, publishing, judge launch, ledger/shared-state/source edits, ACCEPT status, or round-counter reset was performed. A preliminary audit help probe returned usage error; the actual audit was rerun with explicit files and `--no-llm`. A prompt-file patch format error was corrected by writing `generation_prompts.json`. No image generation call failed.

Generator outputs outside the assigned folder (retained originals; every file copied into this folder):

- `/home/mandrake/.codex/generated_images/01a27cdc-f87e-7231-8698-b9370b30ee7e/exec-cc38be3c-ffc6-4113-8dc1-07bc77a731ee.png`

- `/home/mandrake/.codex/generated_images/01a27cdc-f87e-7231-8698-b9370b30ee7e/exec-626f3681-ea00-4195-9023-8d67eba1c4ea.png`

- `/home/mandrake/.codex/generated_images/01a27cdc-f87e-7231-8698-b9370b30ee7e/exec-85fbe4bd-144a-41c5-86c0-eda3fbe5cafe.png`
