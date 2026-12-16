# RSW_Blarth swimming candidate attempt

Generation failed; no `east.png`, `south.png`, `north.png`, or raw render exists.

- Exact slot: `swanimals/Blarth/Blarth_Swimming` for `RSW_Blarth`. Race XML gives adult drawSize 1; rule canvas is 256×256.
- Read the required rules, both sprite skills, system imagegen skill, current owner notes, race XML, canon entry and art judge brief. Hook was empty at each checked unit.
- Ran the required prior-art lookup successfully at its actual location, `src/RimMandrake/Utils/artpipe/artpipe_state.py`. Found 9 raw text hits without opening every job.
- Extracted and inspected installed swimming east/south/north, walking east, and both field-guide canon images under `refs/`.
- Read retry setting: `testing.art_eval.regen_rounds_before_escalate = 3`; no round counters changed.
- Attempted one full-resolution transparent east master using built-in `image_gen.imagegen`, referencing installed east and field-guide anatomy. Full submitted prompt is in `CANDIDATE.json`.
- Tool returned HTTP 400 `moderation_blocked`, stage `output`, category `other`; request ID `381bf4b6-cc99-42e6-8bb4-3a6e7110613e`. It returned no image, generator path or additional diagnostic reason. No safeguard bypass or alternate generator was attempted.
- South and north depend on the east master and were not attempted.
- Only the reference describe check ran: installed east is RGBA 256×256 with a 248×130 visible subject. Candidate alpha/sprite and facing-size checks could not run because there is no candidate.
- An initial prior-art command used the wrong directory and was corrected. Audit `--help` is unsupported; its source was inspected.
- No candidate hashes, successful art verdicts, independent judge, install, publish, Textures/source/shared-state changes, or `RESULT.md`.

Outside output paths: none returned or created. Exact generator paths: none returned.

Parent action needed: resolve the generator's rejection before another authorized candidate attempt; no artwork is available for art_eval.
