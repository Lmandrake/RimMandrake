# Template: apparel (worn clothing, armour, straps and headgear of humanlike pawns)

Everything above the JSON block is sent to the reviewer as the class module; the JSON block is read by code.

**Three modules.** `garment`: clothing or armour that covers the torso. `partial`: armour plates, open vests,
straps and packs, worn over clothing: the wearer shows past and between them by design. `headgear`: a hood, helmet, cap or mask.

## What the picture is

A RimWorld pawn has a limbless torso and a head, with no arms, hands or legs. Worn clothing is therefore one empty shell in
the shape of that torso, from shoulders to hips, and headgear is an empty shell with the face opening cut clean through.
The missing sleeves and trouser legs are the game's form, never a fault. The game draws the body and head itself, and
draws this picture over them. When the card says `tinted: yes`, the game multiplies the picture by the material's colour,
so the picture is greyscale by design: missing colour is never a fault, and the canon's colours are not asked for.

## Panels you are given

- **facings.png** — south, east and north side by side at ONE scale, each also attached alone. The game mirrors east for
  west.
- **assembled_1.png** — the garment as the game layers it, on vanilla bare people: body types Male, Female, Thin, Fat and
  Hulk from left to right; rows south, east, north. Headgear is shown on one head, south, east, north. A tinted garment is
  shown in one example brown. The bodies, heads and outlines in it are the game's own and are not candidates. Code fitted
  the one drawing to every body type.

## How strict to be

A worn garment is drawn 60 to 100 pixels tall, one view at a time, with a head, hair, other clothing and a weapon over it.
The harm this review guards is a player who notices that the clothing is wrong. Report a blocking code only for what a
player would notice at 100 pixels, or at once in the assembled panel. A patch, tear, crease, knot, buckle, small pouch,
armhole edge or hem thread that differs between two views is `GARMENT_DRIFT`; `F_INCONSISTENT` is for two views a player
would take for two different garments: another cut, a missing plate or belt, cloth against metal. Straps that lie over the
back of the neck on north are how the game layers them, not a fault.

## How to look

1. **Facings.** South = the front. North = the back: no chest fastenings, no face opening, no visor. East = a true side
   view, its front to the screen's right. None is an overhead view.
2. **The same garment on every facing**: the same cut, material, belt and main plates, turned with the body.
3. **Nobody inside.** No skin, face, hair, hands, legs or mannequin is painted; the inside of a collar may be dark.
4. **It covers its wearer** (module `garment`). On the assembled panel the torso's shoulders and sides do not show past
   the garment's outline, except where the garment is open by design (an open cloak or vest, armholes).
5. **The face opening** (module `headgear`): where the garment is described as open, the face shows through; where it is a
   closed helmet or mask, the face does not show past it.
6. **It is the thing the card describes**, and it reads as that thing at play size. Its fictional setting is a worn
   space-western frontier: patched cloth, scuffed plate.
7. **Style.** Painterly, matte, realistic; no thick drawn outline, no cel shading, no photo, no 3D render.

```json template
{
  "template": "apparel",
  "version": "apparel@v1",
  "modules": ["garment", "partial", "headgear"],
  "required_panels": {"*": ["south", "facings", "assembled"]},
  "checklist": [
    {"id": "SOUTH_FRONT",  "q": "Which side does south show? It must be the front.", "code": "F_SOUTH_NOT_FRONT"},
    {"id": "NORTH_REAR",   "q": "Which side does north show? It must be the back, with no chest fastening, face opening or visor (answer n/a only when no north is attached).", "code": "F_NORTH_FACE"},
    {"id": "EAST_PROFILE", "q": "Is east a side view with its front to the screen's right?", "code": "F_EAST_NOT_PROFILE"},
    {"id": "NO_OVERHEAD",  "q": "Is any facing an overhead/top-down view?", "code": "F_TOPDOWN"},
    {"id": "SAME_THING",   "q": "Would a player take every facing for the same garment: same cut, material, belt and main plates? (Small drift is GARMENT_DRIFT, answer ok.)", "code": "F_INCONSISTENT"},
    {"id": "EMPTY",        "q": "Is it an empty garment, with no skin, face, hair, limbs or mannequin painted?", "code": "WEARER_PAINTED"},
    {"id": "COVERS",       "q": "On the assembled panel, does it cover the torso of every body type except where it is open by design?", "code": "WEARER_UNCOVERED", "modules": ["garment"]},
    {"id": "FACE_OPEN",    "q": "On the assembled panel, is the face visible where the description says open, and hidden where it says closed or masked?", "code": "WEARER_UNCOVERED", "modules": ["headgear"]},
    {"id": "SUBJECT",      "q": "Is it the garment the card describes?", "code": "X_WRONG"},
    {"id": "STYLE",        "q": "Painterly, matte and realistic, not cel-shaded, thickly outlined, photo or 3D?", "code": "STYLE_CARTOON"},
    {"id": "OURS",         "q": "Is it our own art, not a donor/vanilla stand-in or placeholder?", "code": "DONOR"},
    {"id": "ALPHA",        "q": "Clean cut-out: no backdrop, halo or shadow baked in?", "code": "ALPHA_HALO"},
    {"id": "LEGIBLE",      "q": "At 32 px per cell does it still read as what it is?", "code": "LEGIB_32"}
  ]
}
```
