# Template: droid (robots that are pawns: battle droids, protocol droids, astromechs, probes, walkers)

Everything above the JSON block is sent to the reviewer as the class module; the JSON block is read by code.

**One module.** `droid`: one whole painted figure that the game shows as a pawn.

## What the picture is

A RimWorld pawn picture of a robot, standing still or hovering, whole from head to feet. The game draws any weapon it carries, so
empty hands are right. Compact proportions (a large head, a stout body, short thick legs) and simplified small parts are the
game's form, never a fault, even where canon says tall, thin or small-headed. When the
card says `tinted: yes`, droids of several colours share the picture: the game multiplies it by each droid's colour, so it is grey
by design, except for glowing lights; missing colour is then never a fault.

## Panels you are given

- **facings.png** — south, east and north side by side at ONE scale, each also attached alone. The game mirrors east for west.
- **assembled_1.png** — the droid as the game draws it, beside a vanilla person at true relative size: south, east, north; one
  row for each colour that a tinted droid comes in. The person is the game's own and is not a candidate.
- **canon_pictures.png** (when given) — the droid in the films, games or books: a reference, not a candidate.

## How strict to be

A droid is drawn 60 to 100 pixels tall, one view at a time. The harm this review guards is a player who notices that the
droid is wrong: another machine, a side view that faces left, two views that are two robots, a missing head or leg. A rivet,
scuff, cable, panel line, small lamp or finger that differs between two views is `DROID_DRIFT`; `F_INCONSISTENT` is for two views a
player would take for two different robots: another head, another count of legs or arms, another main colour. A canon line about a part
too small to see at 100 pixels is never a blocking failure.

## How to look

1. **Facings.** South = the front, its face or main lens toward the camera. North = its back: no face, no main lens. East = a
   true side view, its front to the screen's right. None is an overhead view. A round or box-shaped droid may look nearly alike from
   every side; then a panel, lens or vent tells the front from the back.
2. **The same robot on every facing**: the same head, limbs and main plates, turned with the body.
3. **Canon.** Answer each Must show line of the card's canon entry. An Engine limits line is never a failure.
4. **It is the droid the card describes**, and it reads as that droid at play size.
5. **Style.** Painterly, matte, realistic worn metal; no thick drawn outline, no cel shading, no photo, no 3D render.

```json template
{
  "template": "droid",
  "version": "droid@v1",
  "modules": ["droid"],
  "required_panels": {"*": ["south", "east", "north", "facings", "assembled"]},
  "checklist": [
    {"id": "SOUTH_FRONT",  "q": "Which side does south show? It must be the front, with the face or main lens toward the camera (answer ok when the droid has no face and looks alike from every side).", "code": "F_SOUTH_NOT_FRONT"},
    {"id": "NORTH_REAR",   "q": "Which side does north show? It must be the back, with no face or main lens.", "code": "F_NORTH_FACE"},
    {"id": "EAST_PROFILE", "q": "Is east a side view with its front to the screen's right?", "code": "F_EAST_NOT_PROFILE"},
    {"id": "NO_OVERHEAD",  "q": "Is any facing an overhead/top-down view?", "code": "F_TOPDOWN"},
    {"id": "SAME_ROBOT",   "q": "Would a player take every facing for the same robot: same head, same count of limbs, same main plates and colour? (Small drift is DROID_DRIFT, answer ok.)", "code": "F_INCONSISTENT"},
    {"id": "SUBJECT",      "q": "Is it the droid the card describes?", "code": "X_WRONG"},
    {"id": "CANON",        "q": "Does it show every Must show line of the canon entry that can be seen at 100 pixels (n/a without a canon entry)?", "code": "DESC_MISS"},
    {"id": "WHOLE",        "q": "Is the whole robot in the picture, with no part cut off by the frame or missing?", "code": "X_WRONG"},
    {"id": "STYLE",        "q": "Painterly, matte and realistic, not cel-shaded, thickly outlined, photo or 3D?", "code": "STYLE_CARTOON"},
    {"id": "OURS",         "q": "Is it our own art, not a donor/vanilla stand-in or placeholder?", "code": "DONOR"},
    {"id": "ALPHA",        "q": "Clean cut-out: no backdrop, halo or shadow baked in?", "code": "ALPHA_HALO"},
    {"id": "LEGIBLE",      "q": "At 32 px per cell does it still read as what it is?", "code": "LEGIB_32"}
  ]
}
```
