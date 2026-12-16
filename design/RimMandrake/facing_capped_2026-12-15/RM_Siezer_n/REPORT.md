# RM_Siezer_n candidate set

Generated `east.png`, `south.png`, and `north.png`, each 512×512 RGBA for adult drawSize 3.75. Raw renders are retained. Built-in image_gen drew east first from installed art; south and north were individually derived from that master. No installation or ACCEPT verdict.

Validation: offline facing-set metric audit passes (size spread 14.6%, anchor drift 0.2%). Ground-camera swimmer scale truth is `ok`. Alpha, boundaries, decoded-pixel duplicates, facing symmetry, and facing heights produce no art_checks findings. All borders are transparent. Maker inspected the full sprites and `PREVIEW.png` at 128 and 32 px/cell beside a repository human anchor. Independent art_eval was not launched.

Failures and limits: first north render repeated the overhead defect and is retained only as `north_attempt1_raw.png`; selected north uses stronger rear foreshortening. Installed-reference sprite comparisons REJECT all three for changed dimensions/aspects/origins; these results remain in `VALIDATION.json`. South additionally has a 0.05% faint-alpha warning confined within its silhouette (soft antialiasing). The initial artpipe search used a missing script path; rerunning the correct `Utils/artpipe/artpipe_state.py` located existing jobs before generation. No generator tool failed.

Read the retry setting as 3; source round 3 and all shared counters remain untouched. No canon entry exists for this species; the XML and installed design supplied its anatomy. `CANDIDATE.json` holds final file/pixel SHA256 values and validation; `PROMPTS.json` holds every prompt; `CONFORM.json` records isotropic packing; `OUTSIDE_OUTPUTS.json` records generator provenance.

Outside output files (built-in generator originals only):

- `/home/mandrake/.codex/generated_images/01a27ccd-487f-7ec2-a08b-cb0fd23964df/exec-707ab6cd-a781-4bfe-bec6-417fdb07034f.png`
- `/home/mandrake/.codex/generated_images/01a27ccd-487f-7ec2-a08b-cb0fd23964df/exec-d4821e30-e32a-4720-b53b-1f140d7957e8.png`
- `/home/mandrake/.codex/generated_images/01a27ccd-487f-7ec2-a08b-cb0fd23964df/exec-d6a76570-cb2d-4db1-8934-5159d7f58665.png`
- `/home/mandrake/.codex/generated_images/01a27ccd-487f-7ec2-a08b-cb0fd23964df/exec-20452674-76e4-4320-8f0d-559b44f06071.png`

No other outside output files were created. No Textures, source code, ledger shards, shared batch state, or kept installed images were changed.
