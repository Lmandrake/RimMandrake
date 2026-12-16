Created one complete second candidate set for the living swimmer `RM_CrimsonOpee`, using five individual built-in imagegen calls. East is the corrected master; both end views derive from it. Exact prompts and every raw render are preserved in `raw/`, including the two superseded attempts. R1 remains unchanged (38 file hashes checked). No judging, install, publishing, shared-state writes or additional workers were performed. Acceptance is pending parent review.

Artist observations: east has one low, shallow, scalloped horizontal tail fan; south keeps its exposed edges low behind the flanks; north presents its broad shallow fan nearest the camera. Front plates have centered raised tips, and rear plates have pointed overhangs and shaded undersides. The first front render curled its hooks sideways; its targeted repeat foreshortened them along the midline. The first rear render added background haze and was replaced. These are maker observations, not an acceptance verdict.

All final files are 1024×1024 RGBA, the rule canvas for drawSize 9, achieving 113.78 canvas px/cell at the generator ceiling. Conformation used uniform premultiplied BOX downsampling and transparent seating, with no rotation or anisotropic stretching. Cleared only sub-visible export alpha<=16 before and after resizing; raw files are untouched.

| Check | Actual result |
|---|---|
| Visible spans, east / south / north | 900×432 / 855×460 / 937×460 px |
| Alpha range and corners | 0–255; all corner alpha 0 |
| Faint alpha 1–31, E / S / N | 0.060% / 0.053% / 0.066% |
| Mid alpha 32–223, E / S / N | 0.482% / 0.414% / 0.533% |
| Facing-scale lint, elevation swimmer | ok; S/E and N/E height 1.067; N:S width 1.096 |
| Cross-facing audit, offline only | exit 0; major-axis spread 9.3%; anchor drift 0.1% |
| Alpha / boundary / duplicates / height / symmetry | no findings; three distinct pixel hashes |
| R1 preservation and outside raw copies | 38 unchanged files; all five copies hash-identical |

Unresolved: installed-reference footprint comparisons reject changed geometry in all three views. Comparisons to r1 reject the wider south (+11%) and north (+39%), their aspect and x-origin; east has only an antialiased-edge warning. Logs are retained in `validation/reference_comparisons.json`; no distortions were applied to satisfy the old geometry. Parent review must decide actual body scale/foreshortening, camera, hooked-tip correspondence and same-fan anatomy. The metric audit skipped its viewpoint model with `--no-llm`; no camera, canon/style or in-game acceptance is claimed. Final previews were inspected at 512px canvas and at 32 px/cell (`validation/preview_288.png`).

Read `testing.art_eval.regen_rounds_before_escalate = 3` at revision 1191. One targeted repeat per end facing; no round counters changed. Two local bookkeeping errors (multiline patch formatting and validation-root resolution) were corrected before final checks. `CANDIDATE.json` records maker-only review-evidence provenance; keep prior verdicts and maker conclusions out of the next blind reader’s input.

PROVE (parent, after any authorized install): spawn `RM_CrimsonOpee` in deep water and turn east, south and north at close zoom and 32 px/cell.
EXPECT: one rust-red swimmer retains its horizontal fan and raised backward hooks; face/tongue visible from front, hidden from rear, no apparent size jump.
LIES: equal bounding-box heights do not prove equal anatomical scale, a rear camera, correct hook relief, or which texture the game loaded. Live check UNRUN.

Outside generated files (all retained and copied into `raw/`):
- `/home/mandrake/.codex/generated_images/01a27ce5-a9bb-7503-b2d5-dc5169a520d0/exec-64d0161e-027a-42ce-afd0-03d998155b9a.png`
- `/home/mandrake/.codex/generated_images/01a27ce5-a9bb-7503-b2d5-dc5169a520d0/exec-592210ef-a505-419f-80c0-cc4c7083b31c.png`
- `/home/mandrake/.codex/generated_images/01a27ce5-a9bb-7503-b2d5-dc5169a520d0/exec-f5de87c6-90d2-4975-8371-982d6acf19e9.png`
- `/home/mandrake/.codex/generated_images/01a27ce5-a9bb-7503-b2d5-dc5169a520d0/exec-b491533f-2d1c-4d4f-b4df-5bf52e48b60d.png`
- `/home/mandrake/.codex/generated_images/01a27ce5-a9bb-7503-b2d5-dc5169a520d0/exec-dd67daf8-8d51-456e-8904-c1a6d6a238d7.png`
