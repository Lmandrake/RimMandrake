# Severity policy — what blocks, decided by policy, never by model mood

The pilot ([history.md](history.md), 47 Weeping Stones subjects) showed the failure this file
exists for: **Opus named the user's defect on 15 of 16 REDO rows but filed 7 of them as minor follow-ups and
kept the picture.** Perception was fine; severity was not. So a reviewer reports *what it saw* as reason codes,
and this table decides whether each code blocks. The model's own severity guess is recorded beside it (so a
disagreement is visible) but never used.

Rules of the table:

- **blocking** = identity and contract: wrong surface on a facing, the subject's defining feature missing, reads
  as a familiar Earth animal when it is invented, donor/placeholder art, baked backdrop, a catch that is not a dead
  specimen of its living animal, a pipe bore in the wrong plane. Any blocking finding stops an auto-accept.
- **polish** = improvements the user has kept pictures with: scale tweaks (often a `drawSize` def fix, not new
  art), legibility at 32 px (advisory, brief B2), a stray harness on one facing (Tirbak), raised grounded wings
  (Dactillion), an overhead view on a wall-clinger (Sillik), "wants more variants". Recorded, never a regen on
  its own.
- `polish_when` lists card facts that demote a blocking code for that subject only. Each demotion is the
  the user's observed tolerance, cited. A matching `polish_unless` fact keeps the code blocking.
- **gross** codes (`X_*`) are blocking and also make the Opus band `really_bad` at any confidence.
- `templates` lists the templates whose reviewers see a code; a code without it is shown to every reviewer.
- `X_INPUT` is not a severity: an incomplete card never reaches a model (decision `HOLD_INPUT`).

- `polish_when_kept_facing_shares` demotes one finding, not the code: on a card with `kept_facings` (the user-kept
  installed facings of a view-only redraw), a finding whose `where` says a kept facing shows the fault too is polish
  and carries `inherited_from`. A finding on the new views only, an empty `where`, or a `where` with a negation
  ("east is fine", "except east") or "new"/"only" stays blocking (`policy.inherited_from`).

The user accepted diagonal front and rear views on 2026-12-02 for an animal that does not lend itself to a head-on
view: "If the animal doesn't lend itself to look at head-on, turning it a little diagonal helps." Such an animal has a
long body that a head-on view shrinks to its cross-section: a fish, an eel, a serpent, a long low walker (Vhakk is a
walker). Keep the required front or rear readable when the body turns diagonally. A tilted side view, reversed facing,
or straight overhead view still fails. The codes stay blocking: the reviewer decides whether the diagonal is right.

A new code, or a code moved between columns, is a **criteria change**: add a row to the criteria ledger
(`criteria_ledger.md`), bump `version`, and re-run the regression set before the new version decides anything.

```json policy
{
  "version": "severity@v11",
  "high_confidence": 0.8,
  "codes": {
    "F_NORTH_FACE":        {"brief": "C1", "default": "blocking", "means": "north shows a face or eyes; north is the rear"},
    "F_SOUTH_NOT_FRONT":   {"brief": "C1", "default": "blocking", "means": "south shows a profile, rear, or overhead view with no clear front. For an animal whose long body a head-on view shrinks to its cross-section (a fish, eel, serpent or long low walker), a front turned a little diagonal and seen from above, with the face clearly toward the camera, satisfies the front checklist. A front that reads as a tilted side view still fails"},
    "F_TOPDOWN":           {"brief": "C1", "default": "blocking", "means": "a facing is a straight overhead view instead of the game camera. For an animal whose long body a head-on view shrinks to its cross-section (a fish, eel, serpent or long low walker), a raised diagonal front or rear view satisfies the overhead checklist if it still clearly shows the required front or rear",
                            "polish_when": ["body_plan:wall_clinger", "body_plan:serpentine"],
                            "polish_unless": ["module:swimmer"],
                            "why_polish": "owner kept Sillik (overhead wall-clinger), Weeping Stones 2026-10-10"},
    "F_SIZE_JUMP":         {"brief": "C2", "default": "blocking", "means": "one facing markedly bigger or smaller"},
    "F_INCONSISTENT":      {"brief": "C2", "default": "blocking", "means": "facings disagree on anatomy/palette, or a structure does not turn with the body"},
    "F_MISSING":           {"brief": "C2", "default": "blocking", "means": "a facing the template needs is absent"},
    "SCALE_WRONG":         {"brief": "D1", "default": "polish",   "means": "size beside the human contradicts the description",
                            "why_polish": "owner kept Rockfinger with 'make it 50% larger'; size is usually a drawSize fix"},
    "RES_LOW":             {"brief": "D2", "default": "polish",   "means": "soft or upscaled at max zoom"},
    "LEGIB_32":            {"brief": "B2", "default": "polish",   "means": "does not read at 32 px/cell (advisory by the brief)"},
    "STYLE_CARTOON":       {"brief": "B1", "default": "blocking", "means": "cute, toy-like, flat cel, sticker"},
    "STYLE_OFF":           {"brief": "B1", "default": "blocking", "means": "not painterly vanilla: photo, 3D render, pixel art, heavy keyline"},
    "STYLE_EARTHLY":       {"brief": "B1", "default": "blocking", "means": "an invented creature/plant reads as a familiar Earth species",
                            "polish_when": ["earth_body_named", "not_invented"],
                            "why_polish": "owner kept Burrak/Vobbal whose def text names the Earth body; canon and vanilla subjects are not invented"},
    "DEPARTURE_MISSING":   {"brief": "E4", "default": "blocking", "means": "a required departure from the nearest Earth animal (card `departures`) is absent",
                            "polish_when_kept_facing_shares": true,
                            "why_polish": "a view-only redraw (card `kept_facings`) cannot add what the owner-kept facing lacks: he ordered front and back only, keeping the side (card 2026-11-28, 'Redraw front and back only')"},
    "DESC_MISS":           {"brief": "A2", "default": "blocking", "means": "the description's defining feature is missing or wrong (a fruiting plant without its fruit)"},
    "CANON_MISS":          {"brief": "A2", "default": "blocking", "means": "a canon Must show line fails (never for an Engine limit, A4)"},
    "SIBLING_MISMATCH":    {"brief": "B3", "default": "blocking", "means": "reads as a different artist or size class than the owner-kept siblings"},
    "OWNER_NOTE_IGNORED":  {"brief": "E4", "default": "blocking", "means": "an owner note on the subject is not honoured"},
    "DONOR":               {"brief": "E1", "default": "blocking", "means": "borrowed art from another mod or vanilla"},
    "PLACEHOLDER":         {"brief": "E2", "default": "blocking", "means": "a stand-in: wrong species, retint, script-drawn shape"},
    "ALPHA_HALO":          {"brief": "D4", "default": "blocking", "means": "backdrop, halo, ground patch, painted shadow or scenery baked in"},
    "FOOTPRINT":           {"brief": "D3", "default": "blocking", "means": "overflows its cells badly or floats tiny inside the canvas"},
    "ANCHOR":              {"brief": "D3", "default": "blocking", "means": "a plant not standing on its base (floating, cut off, trunk off-centre)"},
    "LUMP":                {"brief": "A2", "default": "blocking", "means": "reads as a blob or hill rather than the thing"},
    "CONSTRUCTED":         {"brief": "A2", "default": "blocking", "means": "a natural thing that looks man-made"},
    "FLYER_BODY_MOVES":    {"brief": "C4", "default": "blocking", "means": "flight frames: body bobs or changes; only wings may move"},
    "FLYER_HEAD_MOVES":    {"brief": "C5a", "default": "blocking", "means": "flight frames: the head shifts or the eyes do not stay level"},
    "FLYER_WING_BAKED":    {"brief": "C5a", "default": "blocking", "means": "a wing is baked into the body (the plate), so two wings show while one flaps"},
    "FLYER_WING_SPECKS":   {"brief": "C5a", "default": "blocking", "means": "a wing breaks into specks or static-like noise where it turns edge-on"},
    "FLYER_BODY_RIP":      {"brief": "C5a", "default": "blocking", "means": "body pixels leave with a lifted wing, or the body is left a straight sliced side"},
    "FLYER_PART_MISSING":  {"brief": "C5a", "default": "blocking", "means": "a facing lacks art for one of its parts: an empty quadrant, a wing that never moves"},
    "FLYER_WINGS_GROUNDED":{"brief": "C5", "default": "polish",   "means": "grounded sprite shows raised/spread wings",
                            "why_polish": "owner kept Dactillion with raised grounded wings, 2026-10-10"},
    "SWIM_WATERLINE":      {"brief": "C2", "default": "polish",   "means": "swimming lane does not read as the body at the surface"},
    "GEAR_EAST_ONLY":      {"brief": "C2", "default": "polish",   "means": "gear or harness on one facing only",
                            "why_polish": "owner kept Tirbak's east-only harness, 2026-10-10"},
    "CATCH_WRONG":         {"brief": "A2", "default": "blocking", "means": "the catch is not the caught species (differs from the living art)"},
    "CATCH_POSE":          {"brief": "A2", "default": "blocking", "means": "the catch is posed alive (mid-swim, mid-leap, propped up) instead of a dead specimen lying on the ground"},
    "DUPLICATE":           {"brief": "C2", "default": "blocking", "means": "two facings or variants are the same picture"},
    "WANTS_VARIANTS":      {"brief": "B3", "default": "polish",   "means": "a single own-art picture where a random pool is wanted (ground cover, bush)"},
    "CAM_WRONG":           {"brief": "C3", "default": "blocking", "means": "not the building camera (35 degrees; round top an ellipse ~0.56): a side elevation or a circle facing the camera"},
    "BORE_PLANE":          {"brief": "C6", "default": "blocking", "means": "a pipe/hose shows its open bore where it does not turn toward the camera"},
    "PORT_MISFIT":         {"brief": "C6", "default": "blocking", "means": "a coupler, hose or cord does not meet its port at the same cell, height and plane"},
    "WALL_LEAN_WRONG":     {"brief": "C3", "default": "blocking", "means": "a wall-mounted/wall-leaning facing leans or is drawn in the perspective of the wrong wall side"},
    "WALL_AXIS_WRONG":     {"brief": "C3", "default": "blocking", "means": "a wall-climbing fixture's long axis runs along the wall (north-south on an east/west wall) instead of from the rim down into the pit"},
    "PORT_UNDRAWN":        {"brief": "C6", "default": "blocking", "means": "a code-defined port has no drawn connector there, or a drawn connector is not a code port"},
    "LAYER_ORDER":         {"brief": "C3", "default": "blocking", "means": "what is in front does not draw in front in the assembled view"},
    "F_EAST_NOT_PROFILE":  {"brief": "C1", "default": "blocking", "means": "a head's east is not a true side profile looking to the screen's right (three-quarter view, or looking left)"},
    "HEAD_BAKED_EXTRAS":   {"brief": "A2", "default": "blocking", "means": "a head texture has a human hairstyle, beard, headgear, clothing or body painted on (the game draws those on top)"},
    "ATTACH_MISFIT":       {"brief": "C6", "default": "blocking", "means": "a head attachment (montrals, lekku, horns) does not grow from the skull where canon puts it, floats, or cuts through the face"},
    "WEARER_PAINTED":      {"brief": "A2", "default": "blocking", "templates": ["apparel", "weapon"], "means": "a worn garment has skin, a face, hair, limbs or a mannequin painted in it (the game draws the wearer)"},
    "WEARER_UNCOVERED":    {"brief": "C6", "default": "blocking", "templates": ["apparel"], "means": "worn, a garment leaves the torso bare where it should cover it, or headgear hides a face it should show (or shows one it should hide)"},
    "GARMENT_DRIFT":       {"brief": "C2", "default": "polish",   "templates": ["apparel"], "means": "worn clothing: a patch, tear, crease, knot, buckle, small pouch, armhole edge or hem thread differs between facings, too small to see at play size"},
    "HEAD_DRIFT":          {"brief": "C2", "default": "polish",   "templates": ["head"], "means": "a head: the face is painted finer or smoother than the skull, or a wrinkle, spot, tattoo edge or hair strand differs between facings, seen only in the full-size picture and not at play size"},
    "DROID_DRIFT":         {"brief": "C2", "default": "polish",   "templates": ["droid"], "means": "a droid: a rivet, scuff, cable, panel line, small lamp or finger differs between facings, too small to see at play size"},
    "WEAPON_AIM":          {"brief": "C3", "default": "blocking", "templates": ["weapon"], "means": "a carried weapon is not an exact side view along the line the card states, or its muzzle, blade or striking end is at the wrong end, so it points wrong in the hand"},
    "HEAD_ENVELOPE":       {"brief": "D3", "default": "blocking", "means": "measured by code: the skull or its appendages fall outside the painted-head envelope (head_envelope.json)"},
    "SKIN_NOT_GREY":       {"brief": "B4", "default": "blocking", "means": "a skin-tinted head or attachment carries painted hue: the skin shader multiplies it into every skin tone"},
    "MATERIAL_PAINT":      {"brief": "B4", "default": "polish",   "means": "colour reads as a coat of paint, not the material"},
    "X_BLANK":             {"brief": "D4", "default": "gross",    "means": "nothing rendered"},
    "X_WRONG":             {"brief": "A2", "default": "gross",    "means": "not the named subject at all"},
    "X_CROP":              {"brief": "D3", "default": "gross",    "means": "cut off by the canvas"},
    "X_INPUT":             {"brief": "-",  "default": "input",    "means": "the card is incomplete; never judged"}
  }
}
```
Replay before tuning a threshold. Loosening F_SIZE_JUMP (height_spread<=.45 -> polish) or a DEPARTURE_MISSING confidence floor (.5) looked like the cure for over-blocking, but replaying recorded Opus/GPT replies against 88 user-labelled pictures raised POS ACCEPT only 3->7 of 40 at the cost of ACCEPTing 3 of 26 pictures he purged. Spread and finding confidence overlap between wanted and rejected art (DEPARTURE_MISSING sits at .85-.95 on wanted live art): the blocker is what the judge believes, not where the line sits, so fix by prompt or head-to-head, not threshold. Data: `D:\ClaudeWork\rimmandrake\pipeline_tuning\sizejump_floor_replay_2026-10-24.json`.
The F_TOPDOWN `polish_when body_plan:wall_clinger` row demotes a dorsal north to polish, so GPT's targeted second look is never asked about it. The demotion keys on the body plan, not on whether the creature is drawn ON a wall: a free-hanging canopy climber (RM_CanopySwinger, card says wall_clinger) was ACCEPTED although Opus wrote 'a dorsal layout ... like a lizard photographed from above' for north, the exact defect in the 2026-09-15 north/south ruling. Open: narrow the demotion to creatures drawn on a vertical surface, or pass demoted F_TOPDOWN findings to GPT as concerns.
