# Drum and ring pixel handoff

Coordinates are on the conformed final PNGs, with top-left origin, x right and y down. The JSON binds every measurement to the full PNG SHA-256. West mirrors east. Canvas dimensions and quads are included. The eye measurements have an estimated four-pixel uncertainty; across-axis top edges were checked against opaque alpha runs.

The renderer now consumes these points. Three timber look east views use explicit visible upper-rim attachments because a bearing post covers the centre-top; clear end views use the higher tangent. The winch pictures carry no rope, cable or chain. Each far-bank peg has an open rigid metal ring.

| Winch picture / facing | Drum centre px | Radius aid px | Visible upper surface px |
|---|---|---|---|
| Timber/south | [176, 171.0] | 54.0 | [176, 119] |
| Timber/east | [192, 174] | 60 | [192, 114] |
| Timber/north | [212, 167.0] | 49.0 | [212, 120] |
| Timber_Scrapper/south | [174, 171.0] | 49.0 | [174, 124] |
| Timber_Scrapper/east | [192, 194] | 51 | [192, 145] |
| Timber_Scrapper/north | [208, 164.0] | 44.0 | [208, 122] |
| Timber_Industrial/south | [174, 163.5] | 44.5 | [174, 121] |
| Timber_Industrial/east | [192, 151] | 54 | [151, 116] |
| Timber_Industrial/north | [218, 163.5] | 44.5 | [218, 121] |
| Timber_Modern/south | [175, 194.0] | 46.0 | [175, 150] |
| Timber_Modern/east | [176, 159] | 59 | [139, 119] |
| Timber_Modern/north | [219, 186.5] | 43.5 | [219, 145] |
| Timber_Futuristic/south | [176, 168.0] | 44.0 | [176, 126] |
| Timber_Futuristic/east | [168, 149] | 61 | [129, 111] |
| Timber_Futuristic/north | [218, 161.0] | 40.0 | [218, 123] |
| Steel/south | [192, 212.5] | 46.5 | [192, 168] |
| Steel/east | [158, 182] | 63 | [158, 121] |
| Steel/north | [189, 156.0] | 61.0 | [189, 97] |
| Steel_Industrial/south | [160, 240] | 49 | [160, 193] |
| Steel_Industrial/east | [216, 245] | 77 | [216, 170] |
| Steel_Industrial/north | [189, 98.5] | 46.5 | [189, 54] |
| Steel_Modern/south | [148, 159] | 58 | [148, 103] |
| Steel_Modern/east | [192, 148] | 72 | [192, 76] |
| Steel_Modern/north | [232, 158] | 58 | [232, 102] |
| Steel_Futuristic/south | [194, 204.0] | 52.0 | [194, 154] |
| Steel_Futuristic/east | [224, 153] | 58 | [224, 97] |
| Steel_Futuristic/north | [197, 98.0] | 34.0 | [197, 66] |

| Peg style | Canvas px | Quad cells | Ring px | Visible foot px |
|---|---|---|---|---|
| Timber | [256, 384] | [0.225, 0.3375] | [128, 183] | [128, 368] |
| Scrapper | [256, 384] | [0.225, 0.3375] | [125, 192] | [128, 368] |
| Industrial | [256, 384] | [0.225, 0.3375] | [128, 177] | [128, 368] |
| Modern | [256, 384] | [0.225, 0.3375] | [128, 182] | [128, 368] |
| Futuristic | [256, 384] | [0.225, 0.3375] | [128, 164] | [128, 368] |

Source of truth: [pixel_points.json](pixel_points.json). Image verdict: [fresh_judge_art.md](fresh_judge_art.md).

The mechanical checks compare the measured points with the runtime table, mirror and fixed-anchor behavior, and peg ring placement. These checks do not grade picture quality. The offline pick-sheet scenes omit the game-drawn line to keep the drum and ring visible. A real-game screenshot of the new set is a separate observation.
