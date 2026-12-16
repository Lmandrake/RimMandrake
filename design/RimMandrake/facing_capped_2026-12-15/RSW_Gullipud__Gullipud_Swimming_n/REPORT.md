# Gullipud swimming candidate set

Generated one complete set with built-in `image_gen__imagegen`: a new east master, then separate south and north redraws derived from that master. All three raw renders are native 1254×1254 with alpha. Final `east.png`, `south.png`, and `north.png` are 256×256, the rule canvas for XML adult drawSize 1.0 (also shared by juvenile drawSize 0.75). Uniform premultiplied-alpha BOX downsampling only; no rotation, silhouette stretching, or copied facings. Prompts are in `PROMPTS.json`.

Installed and canon references were extracted into `refs/` and inspected before drawing. `artpipe_state.py find --names-only --no-resolve --no-legacy RSW_Gullipud` found the three prior escalated north attempts. Control hook returned no stop before each generation and validation. Retry setting is 3 at revision 1191; no retry counter changed and no extra round started.

Offline `facing_set_audit.py --no-llm` PASS: 7.0% major-size spread, 8.2% anchor drift, clear corners, real alpha, coherent mean palette, unique facing hashes. Preview inspected at 256 px and 32 px. This metric pass is not an art acceptance.

**Unresolved:** elevation facing-scale lint FLAGs north: height/east 1.348 against upper bound 1.200, bottom anchor +0.082 canvas. The rear has no face or eyes, but still shows too much dorsal back. South adds red transverse shoulder marks and a spine at its apex; these need the parent’s coherence judgment. All three old-reference sprite comparisons REJECT changed span/aspect/origin; logs preserve exact findings. All carry a faint-alpha warning within silhouette. No independent art evaluation or camera verdict was run. No ACCEPT claimed.

Three imagegen calls succeeded; no drawing tool failure. Initial prior-output lookup used the wrong utility directory and initial settings syntax was wrong; both were corrected before drawing. A prompt-file patch initially missed its expected line and was corrected.

No installation, publishing, Textures, source code, ledger shards, shared batch state, or RESULT.md writes. Parent owns judging and landing. Stop after this one set.

Final SHA-256:

- `east.png`: `520657b13d4791d3ed1bbae979dc40ec515888685c8504852e58fd06ca3281d8`
- `south.png`: `ec5aba46b614232451e7382504a0a728d536d2ab36eb2347d05a6814f126835c`
- `north.png`: `9a6ab9c72e66b67f595ea31846bd28dca1d78d7e3545c37130d261ac3073243b`

Every outside output (original generator files retained; copies are in this subject folder):

- east: `/home/mandrake/.codex/generated_images/01a27cdc-f39e-7262-ac4f-3dbdc463e963/exec-e12a4d2f-6508-4442-bfc8-e19c450ff6c8.png`
- south: `/home/mandrake/.codex/generated_images/01a27cdc-f39e-7262-ac4f-3dbdc463e963/exec-cad66765-e391-4ef2-82ad-c227776501a1.png`
- north: `/home/mandrake/.codex/generated_images/01a27cdc-f39e-7262-ac4f-3dbdc463e963/exec-ba3d39af-7113-4fab-bd92-20c5c7c3a958.png`

No other intentional outside outputs. Exact provenance and validation are in `OUTSIDE_OUTPUTS.json` and `CANDIDATE.json`.
