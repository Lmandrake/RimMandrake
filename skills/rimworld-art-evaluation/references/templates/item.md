# Template: item (medicine, implants, crystals, droid parts, belts, resources: things that lie on the ground)

Everything above the JSON block is sent to the reviewer as the class module; the JSON block is read by code.

**Two modules.** `single`: an item with one picture. `pile`: an item that the game shows as a pile that grows with the
count; code lays the pile from copies of the one unit you see, so the copies are alike by design.

## What the picture is

One object, or one unit of a resource, as it lies on the ground, in the inventory and in every trade and craft list. No
facings, no wearer. Any angle that shows what the object is will do.

## Panels you are given

- **single.png** — the picture as installed. Code already scaled it into the shipped picture's box.
- **scale.png** — every picture of the item on the ground beside a vanilla person, at the size the game draws it. The person
  is not a candidate, and the row of piles is not one scene.

## How strict to be

An item is drawn 30 to 70 pixels wide. The harm this review guards is a player who cannot tell what the thing is, or takes it
for another. Report a blocking code for what a player would notice at that size. A small difference of fittings, screws or
trim from the description is not a finding. A greyscale picture is right when the card says that the game tints it.

## How to look

1. **It is the object the card describes**: the shape reads at play size, and its colours are roughly those the card names
   (they tell one variant from another).
2. **The object alone**: no hand, person, table, shelf, second kind of object, writing or backdrop. Small parts that belong to
   it (vials in an open case, cut wires, chips off a stone) are part of it.
3. **Whole**: nothing cut off at the edge.
4. **Style.** Painterly, matte, realistic, worn; no thick drawn outline, no cel shading, no photo, no 3D render. A glow, a
   lens and glass may shine.

```json template
{
  "template": "item",
  "version": "item@v1",
  "modules": ["single", "pile"],
  "required_panels": {"*": ["single", "scale"]},
  "checklist": [
    {"id": "SUBJECT",  "q": "Is it the object the card describes?", "code": "X_WRONG"},
    {"id": "FEATURE",  "q": "Are the parts and colours that tell this item from its relatives present and right?", "code": "DESC_MISS"},
    {"id": "WHOLE",    "q": "Is the whole object inside the picture, nothing cut off?", "code": "X_CROP"},
    {"id": "STYLE",    "q": "Painterly, matte and realistic, not cel-shaded, thickly outlined, photo or 3D?", "code": "STYLE_CARTOON"},
    {"id": "OURS",     "q": "Is it our own art, not a donor/vanilla stand-in or placeholder?", "code": "DONOR"},
    {"id": "ALPHA",    "q": "Clean cut-out: no backdrop, halo or shadow baked in?", "code": "ALPHA_HALO"},
    {"id": "SCALE",    "q": "Beside the person, does its size fit what it is?", "code": "SCALE_WRONG"},
    {"id": "LEGIBLE",  "q": "At 32 px per cell does it still read as its kind of object?", "code": "LEGIB_32"}
  ]
}
```
