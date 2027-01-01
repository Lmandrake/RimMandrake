# How large the game draws an item: true size, with a floor for what nobody would see

This page is the rule and the measurement behind it. No mod does this yet. The size of each item today and its true size are in the census: `design/RimMandrake/item_true_size_census_2027-01-01.md` and the table beside it.

## His words

Mandrake, by card, 2027-01-01, word for word. "(2)" is the answer "True size for everything" on that card.

> Similar to (1), but like this: We INTENT to use true proportions for everything: a plate of food is actually reasonable about a foot wide, that's still quite legible without modification. Under a foot, a legibility test is applied: if the item glows or is otherwise still quite legible and stand-out, it remains correctly proportioned even if small. Some small insects are also specifically designed to be very small as part of their terror. If the item is too BIG, that is also kept honest. So basically the rule is (2) unless we can measure a perceptional error will result during typical gameplay, then the "smallest size that is still perceptible." I know that's not necessarily clean, but it can be made easier if we define what a "smallest perceptual unit" is for a "boring item" like a grey knife on a stone ground. Likely it's around 1 foot, but that's my guess. We should run some tests, and with our actual art, not the black-outline art of vanilla basegame.

His second answer on that card: one gun has one size in everybody's hands.

## The rule

1. An item is drawn at its true size. One foot is 0.20 of a square, because a person is drawn 1.15 squares tall for 1.75 m.
2. An item at or over the floor is never changed from its true size. What the game draws too big today comes down to its true size, and a true size that is large stays large.
3. An item under the floor is tested by the program below. If it stands out, it keeps its true size.
4. If it does not stand out, it is enlarged until it does, and never beyond the floor.
5. No item is drawn smaller than its true size.
6. A creature or an item that is meant to be tiny keeps its true size. It is named in the list of exemptions. No program guesses it.
7. A gun has one size, on the ground and in every hand.

**The proposed floor is 1.5 feet, which is 0.30 of a square.** It is the smallest perceptual unit for a boring item. His guess was 1 foot; at 1 foot the judges found 63% of the boring items. Mandrake has not yet said his own number: he reads it from his page (§What is not settled). His number replaces 1.5 in one place: `FLOOR` in `src/RimMandrake/Utils/item_size/seen_number.py`.

## The program

`python3 src/RimMandrake/Utils/item_size/seen_number.py <picture.png> --feet <true length> [--glows] [--tiny-on-purpose]`

It prints the seen number on each ground and the size to draw.

- **The seen number is contrast times the square root of the pixels.** Over the pixels that the item covers on the screen, it is the root of the sum of the squared colour distance (CIE Lab) between item and ground. It grows in step with the drawn length.
- The program takes it on five grounds (rough stone, flagstone, sand, dark soil, tiled floor), by day, in shade and in the dark. The worst of the 15 counts.
- **At 40 or more, the item stands out.** The judges found 9 of 10 items at 39 (fitted on 2205 shown items).
- `--glows` is for an item that the game draws at full brightness in the dark.
- The number separates found items from missed items well (0.97, where 1 is perfect and 0.5 is luck). Length alone gives 0.82. The unrest of the ground alone gives 0.52.
- The number from the item's picture agrees with the number from the real game picture (middle ratio 0.99).

What it says for the test items, in feet:

| item | true 0.5 | true 0.75 | true 1 |
|---|---|---|---|
| knife, pistol | 1.5 (the floor) | 1.5 (the floor) | 1.5 (the floor) |
| hammer | 1.48 | 1.47 | 1.48 |
| small box | 0.78 | 0.77 | 1.0 |
| grub | 0.70; 0.5 when it is named as tiny on purpose | 0.75 | 1.0 |
| meal tray | 0.60 | 0.75 | 1.0 |
| glowing crystal | 0.5 | 0.75 | 1.0 |

## Exemptions, by name

Tiny on purpose: the sparkleech grub (`RM_SparkleechGrub`). Mandrake adds the others; a small insect that is not on this list is tested as all other things are.

## The screen and the zoom

The game draws one square at screen height / (2 x camera size) pixels. The camera size is 24 on a new map, and the wheel moves it from 11 to 60.

| picture height | near, 24 | far, 40 | farthest, 60 |
|---|---|---|---|
| 1080 lines | 22.5 | 13.5 | 9 |
| 1440 lines | 30 | 18 | 12 |
| 2160 lines (4K) | 45 | 27 | 18 |
| his ArchBig window, 1840 lines | 38 | 23 | 15 |

- **Typical play is camera size 24, with about 35 to 42 as the far view.** Each map opens at 24, and 532 of 702 saves stand at it. Agents made most saves, so that count is weak evidence of his own habit. The saves that a hand on the wheel left stand at 8 to 22 and at 35 to 42.
- His screen is 3840 x 2160 at 200% scaling. His distance from it is not known.

## The test

Real pictures of the game with our own art, without the black line: vibroblade, DC-17 pistol, hammer, meal tray, component box, glowing crystal, sparkleech grub. Seven sizes, five grounds, three lights, and scenes with no item mixed in. The natural rough stone is the game's own picture, because none of our mods has one. Blind judges (Claude on every picture, and Gemini on part of the near and far pictures of his window) named and placed each thing that they saw. They had no hint.

**A model's eye is not his. The judges only narrow the sizes; his own eye decides.**

Found / shown for the boring items (knife, pistol, hammer), on all grounds and in all lights:

| drawn length | his window, near (38 px a square) | named right, near | his window, far (23 px) | 1080 lines, far (14 px) |
|---|---|---|---|---|
| 0.5 ft | 16/72 (22%) | 2% | 25% | 0% |
| 0.75 ft | 29/75 (39%) | 6% | 40% | 31% |
| 1 ft | 47/75 (63%) | 14% | 62% | 13% |
| 1.25 ft | 67/78 (86%) | 15% | 48% | 28% |
| **1.5 ft** | **73/76 (96%)** | **38%** | **77%** | **24%** |
| 2 ft | 68/74 (92%) | 36% | 87% | 46% |
| 3 ft | 71/75 (95%) | 56% | 94% | 77% |

Found, of 15 shown, for each item at the near view (the first read):

| item | 0.5 | 0.75 | 1 | 1.25 | 1.5 | 2 | 3 ft |
|---|---|---|---|---|---|---|---|
| knife | 0 | 1 | 11 | 13 | 14 | 13 | 15 |
| pistol | 6 | 7 | 8 | 11 | 15 | 13 | 13 |
| hammer | 3 | 10 | 11 | 14 | 15 | 15 | 15 |
| box | 10 | 15 | 15 | 15 | 15 | 15 | 15 |
| tray, crystal, grub (each) | 15 | 15 | 15 | 15 | 15 | 15 | 15 |

- 1.5 feet is the first size at which the judges found more than 9 of 10 boring items.
- Each model alone gives the same floor. At 1.25 feet Claude found 38/45 and Gemini 29/33; at 1.5 feet Claude found 44/45 and Gemini 29/31.
- Tray, crystal and grub were found each time at half a foot, near and in his far view. True size is safe for them, as he expected.
- To see an item and to know what it is are two things. At the floor the judges named only 38% of the boring items.
- In the 15 scenes with no item the judges placed 3 false finds at 38 pixels, none at 23 and 10 at 14.
- All tables, by ground and by light: `python3 src/RimMandrake/Utils/item_size/judge.py score "/mnt/d/ClaudeWork/rimmandrake/art/smallest-seen-size-2027-01-01/scenes"` on Guardian.

## How the census feeds the rule

The census gives the true length and the picture of each item; the program gives the drawn size. A run over its 2703 rows with the floor at 1.5 feet:

| | base game | ours |
|---|---|---|
| true size, at or over the floor | 245 | 640 |
| true size, under the floor and stands out | 252 | 385 |
| enlarged until it stands out | 66 | 11 |
| enlarged to the floor | 0 | 5 |
| under the floor, not tested: its picture was not in the clone of this run | 99 | 949 |
| no true length in the census | 31 | 20 |

Books and papers are most of those that are enlarged (42 of 82). The 1048 items that are not tested need a run in a clone with all art.

The census page names the home of the change (one pass at game start that sets the size on the map and leaves the icon alone) and what it must skip.

## What is not settled

- His own floor. His page: `D:\ClaudeWork\rimmandrake\art\smallest-seen-size-2027-01-01\how_small_can_an_item_be.html`.
- The far view. There the boring items reach 9 of 10 only at 3 feet. The floor is set for the near view, so a player who zooms out loses small dull things.
- A screen of 1080 lines in the far view: even 3 feet gives 77%.
- One glowing item was tested, and one tiny creature, as an item that does not move. A thing that moves is probably easier to see.
