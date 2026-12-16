# Swimming Blarth whole-set candidate

Prepared `east.png`, `south.png`, and `north.png` at the XML adult drawSize 1 rule canvas, **256×256 RGBA**. The supplied east master is unchanged. South and both north attempts independently use that master; north attempt 2 is selected. All raw sources and prompts are preserved.

Offline set audit: exit 0, 10.0% size spread, 0.0% bottom-anchor drift; numeric scale lint: no flags. Transparent corners, visible edge margins and distinct file/pixel hashes verified. Author inspected the 256px/128px composite in `inspection.png`: south faces camera; north shows rump with face/eyes hidden; limbs paddle beside buoyant horizontal bodies.

Reference validator: east exit 0 with boundary-alpha warning; south/north exit 1 on geometry against the older oblique/dorsal poses. These failures and all warnings are retained in `validation.json` and text logs. Numeric checks do not establish camera/canon quality. No judge, installation, accepted verdict, or in-game test. Parent owns final review. The old root candidate remains unchanged.

Retry setting read: **3**; south used 1 new call, north 2. Native east source was located by unique near-identical image comparison, not an exact hash match to the differently sized supplied master; both files and hashes are preserved in `east_provenance.json`.

Outside imagegen originals (retained; hashes/copies in `OUTSIDE_OUTPUTS.json`):

- `/home/mandrake/.codex/generated_images/01a27cec-fb30-7821-9635-d15b373ab1ab/exec-5c29b439-b462-4574-9050-eba7366da729.png` — east_native_original.
- `/home/mandrake/.codex/generated_images/01a27cef-644c-7bd0-9ec1-6595b30d0f67/exec-0a99cc29-ada8-4861-af07-383237ab3ad7.png` — south_attempt_1.
- `/home/mandrake/.codex/generated_images/01a27cef-644c-7bd0-9ec1-6595b30d0f67/exec-ca8e2cd1-16d9-4ab8-ba77-0ab50a67eb62.png` — north_attempt_1.
- `/home/mandrake/.codex/generated_images/01a27cef-644c-7bd0-9ec1-6595b30d0f67/exec-c12c02a1-1caa-4ad3-a021-92d2b0b0c7aa.png` — north_attempt_2.
