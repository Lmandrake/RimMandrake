# Template: weapon (guns, blades, staves, grenades and droid arms that a pawn carries)

Everything above the JSON block is sent to the reviewer as the class module; the JSON block is read by code.

**Two modules.** `ranged`: a gun, launcher, droid arm or grenade. `melee`: a blade, axe, staff or baton.

## What the picture is

One picture of the whole weapon, seen exactly from its side. It lies on the ground, in the inventory and in the pawn's
hand: the game turns this one picture to aim, so its long axis must lie as the card states (level, or on the diagonal), with
the muzzle, blade or striking end to the right. A staff or a two-ended blade has no front end.

## Panels you are given

- **single.png** — the weapon as installed. Code already scaled it into the shipped weapon's box.
- **scale.png** — left: aimed to the right by a vanilla person. Right: carried at rest, facing the viewer. The game draws
  no hands, so the weapon floats in front of the body by design; the person is not a candidate.

## How strict to be

A weapon is drawn 50 to 90 pixels long. The harm this review guards is a player who notices that the weapon is wrong.
Report a blocking code for what a player would notice at that size, or for a canon weapon whose known shape is missing.
Small differences of fittings, screws or scratches from the description are not findings.

## How to look

1. **The line and the end.** An exact side view on the line the card states, front end to the right; on `scale.png` an
   aimed gun points away from the body to the right. The game holds blades, axes and staves nearly upright there.
   `WEAPON_AIM` is for a weapon that would point wrong in the hand: the wrong end to the right, the wrong line, a view
   from above or the front. A slight turn that shows a muzzle's bore or a butt's end face is not a finding, and neither
   are the limbs of a crossbow, which lie across it.
2. **It is the weapon the card describes**: its shape reads at play size, and its finish is roughly the one the card
   names (it tells one variant from another).
3. **The weapon alone**: no hand, arm, stand, second weapon, text or backdrop.
4. **Style.** Painterly, matte, realistic, worn; no thick drawn outline, no cel shading, no photo, no 3D render.

```json template
{
  "template": "weapon",
  "version": "weapon@v1",
  "modules": ["ranged", "melee"],
  "required_panels": {"*": ["single", "scale"]},
  "checklist": [
    {"id": "AIM",      "q": "Is it an exact side view, on the line the card states, with its front end to the right (a two-ended weapon has none)?", "code": "WEAPON_AIM"},
    {"id": "SUBJECT",  "q": "Is it the weapon the card describes?", "code": "X_WRONG"},
    {"id": "FEATURE",  "q": "Are the parts that make this weapon known (bow limbs, emitter head, axe blade, long barrel) present and right?", "code": "DESC_MISS"},
    {"id": "ALONE",    "q": "Is it the weapon alone, with no hand, arm or wearer painted?", "code": "WEARER_PAINTED"},
    {"id": "WHOLE",    "q": "Is the whole weapon inside the picture, nothing cut off?", "code": "X_CROP"},
    {"id": "STYLE",    "q": "Painterly, matte and realistic, not cel-shaded, thickly outlined, photo or 3D?", "code": "STYLE_CARTOON"},
    {"id": "OURS",     "q": "Is it our own art, not a donor/vanilla stand-in or placeholder?", "code": "DONOR"},
    {"id": "ALPHA",    "q": "Clean cut-out: no backdrop, halo or shadow baked in?", "code": "ALPHA_HALO"},
    {"id": "SCALE",    "q": "Beside the person, does its size fit what it is?", "code": "SCALE_WRONG"},
    {"id": "LEGIBLE",  "q": "At 32 px per cell does it still read as its kind of weapon?", "code": "LEGIB_32"}
  ]
}
```
