# The four sea floors, full: big beasts against tiny ones (2027-01-01)

For the look together that Mandrake asked for in the answer of 2027-01-01 about the sea floors: "YES I want teeming life ... but we will need to
look together to see what ratio of bigger beasts makes sense."

The numbers are counts on real sea-floor maps of 250 x 250 cells, made in a live game after the repair of 2027-01-01
(before it, a floor held 3 to 34 beasts). Every beast on them belongs to that sea's own cast.

## What the counts say

The floors are full now, but most of the life is tiny. About three of five beasts on the Scald and nine of ten on the Grey
Sea are tiny, drawn less than half a cell long, so at a normal zoom the eye sees plants and ground. In the four pictures
below only the iridesce herd of the Scald reads as a beast from afar. Many floors hold no large beast at all.

Body size is the game's own number: a person is 1, a muffalo is 2.4.

| sea floor | maps counted | beasts a map (least to most) | tiny (under 0.3) | small (0.3 to under 2.5) | large (2.5 to under 8) | giant (8 and more) | maps with a large or giant beast |
|---|---|---|---|---|---|---|---|
| The Scald | 13 | 91 (43 to 118) | 56 | 30 | 4.2 | 0 | 9 of 13 |
| The Grey Sea | 7 | 360 (317 to 400) | 330 | 29 | 0 | 0.4 | 3 of 7 |
| The Twilight Sea | 8 | 107 (99 to 123) | 79 | 28 | 0.1 | 0 | 1 of 8 |
| The Chill | 8 | 62 (49 to 70) | 56 | 3 | 2.2 | 0 | 4 of 8 |

The large and giant beasts of each cast, and how often a floor holds one:

| sea floor | beast | body size | beasts a map | maps that hold it |
|---|---|---|---|---|
| The Scald | iridesce (the walker) | 5 | 4.2 | 9 of 13 |
| The Grey Sea | reefback | 32 | 0.4 | 3 of 7 |
| The Twilight Sea | lanternwhale | 40 | 0 | 0 of 8 |
| The Twilight Sea | gripping terror | 20 | 0 | 0 of 8 |
| The Twilight Sea | loohn | 2.5 | 0.1 | 1 of 8 |
| The Chill | hesuun | 3.5 | 2.2 | 4 of 8 |

## Two questions for the look

First: shall every sea floor always hold at least one beast of the second table (one reefback, or one herd of iridesce), so that a
diver sees one on each visit? Example: of 13 Scald floors four had no iridesce at all, and of 8 Twilight floors none had a
lanternwhale. The other way is to keep the big beasts as a lucky find, as they are now: about one big beast to twenty tiny or
small ones on the Scald, one to thirty on the Chill, and hardly any on the Grey Sea and the Twilight Sea.

Second: shall the tiny beasts be drawn larger? An essarn of the Grey Sea is a ribbon less than half a cell
long, and from the front it is a line of a few pixels. Drawn at twice that size, the same number of
beasts would make a floor look more alive.

## The pictures

Each picture shows a part of one floor, 118 cells wide, by day, as the game draws it. The rings are drawn on afterwards, one
for each beast: yellow = tiny, light blue = small, pink = large. None of these four parts holds a giant beast.

### The Scald
![The Scald](sea_floors_big_and_tiny_2027-01-01/TheScald.jpg)

### The Grey Sea
![The Grey Sea](sea_floors_big_and_tiny_2027-01-01/GreySea.jpg)

### The Twilight Sea
![The Twilight Sea](sea_floors_big_and_tiny_2027-01-01/TwilightSea.jpg)

### The Chill
![The Chill](sea_floors_big_and_tiny_2027-01-01/TheChill.jpg)

### The beasts at one scale
One beast of each kind that the cameras caught, one sea to a row. Each square is 4 cells wide, cut from these pictures or from
closer ones of the same maps; the beast is in the middle, in the ring, and the number is its body size. The iridesce has no ring,
because it is wider than its square.
![The beasts at one scale](sea_floors_big_and_tiny_2027-01-01/beasts_at_one_scale.jpg)

## How to make it again

`src/RimMandrake/DivingInteraction/northstar/run_sea_floor_animals_live.py` counts floors, and
`src/RimMandrake/DivingInteraction/northstar/shoot_sea_floors.py` takes the pictures. Both need a game with our biomes.
How full a floor is, is the setting "Animals on the sea floors" of the diving mod (100% = as counted here).
