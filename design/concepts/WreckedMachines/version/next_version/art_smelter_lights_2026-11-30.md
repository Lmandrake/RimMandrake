# The automated smelter, cold and working: its light is the fire within (2026-11-30)

Item `RIMMANDRAKE_SPLIT_SMELTER_LIGHTS_FROM_ART_POWER_LIGHTS_THEM`. Written before his look; he approved the art 2026-12-01.

**Installed 2026-12-05** (item `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT`): on his approval of 2026-12-01, the cold picture of each grade and facing is in `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter/<Wrecked|Kludged|Repaired|Pristine>/`, at half size, by `smelter_lights/install_cold.py`; check `selftest_wm_smelter_cold_art.py`. No fire layer and no lit picture is installed.
The grade Refurbished is named Repaired in files and defs.

## His words

- About 10:36 PM PST 2026-11-30 (OWNER:1796107017253143030): "For the smelter art, you should not encode glowing lights
  into an object. Lights should turn on when power is connected not as part of permanent art. But it's ok to keep them
  as suggestions. I think it would be very cool if the light flickered and erratically shone in the kludged and held
  solid in the refurbished with occasional pulses of power from within."
- About 10:45 PM PST 2026-11-30: "Yes, very well. 0.2.0 Wrecked Machines includes the story of kludged->refurbished
  through the color, regularity of presence, and animated flickering or pulsing lights as well."
- About 10:48 PM PST 2026-11-30: "The smelter's lights don't come from bulbs. It is a smelter. It's the presence of (or
  malfunctioning levels of) flame and smoke within."

## For his look

- Pick image: `D:\ClaudeWork\rimmandrake\showings\wreckedmachines_art_20261130\pick\wreckedmachines_smelter_cold_working_pick.png`.
  Rows: the grades. For each facing, `cold` (the permanent picture) beside `working` (cold plus the fire layer). Then
  the south at true scale beside a vanilla human, and each facing working at play zoom.
- Animation: `D:\ClaudeWork\rimmandrake\showings\wreckedmachines_art_20261130\pick\wreckedmachines_smelter_fire_animation.webp`
  (WebP, 10 s, 15 frames a second, 1536 x 1426, 8.7 MB; Chrome plays it). South facing at 120 px a cell. Row 1:
  Kludged "sputter", Refurbished "heartbeat", Pristine "steady". Row 2: Kludged "gutter", Refurbished "surge",
  Pristine "steady".

## What was made

- **Cold** (the permanent picture), Kludged, Refurbished and Pristine, four facings each: no flame, glow or smoke; every
  lamp, LED strip and screen a dark fixture in its place. One Codex edit of each lit picture, laid on the lit canvas
  (scale 0.998 to 1.000, shift 0) and taken only inside the zone that it changed on purpose; outside the zone the cold
  picture is the lit picture to the pixel.
- **Working**: Kludged has four new working pictures. The white and red bulbs of its heat ring are gone; the furnace's
  own fire shows through the openings, malfunctioning: flame in some openings and not others, dirty uneven colours
  (smoky red, sooty orange, sickly yellow), wisps of smoke that leak from openings and from a seam. Refurbished and
  Pristine keep their lit pictures as the working picture: flame in every opening, one clean colour. No new picture.
- **Fire layer**, each of the 12 pairs: the exact alpha-over difference (cold, then the layer with a plain alpha
  blend, gives working). It carries the fire, the smoke and the small powered lamps.
- **Wrecked**: no layer. Measured: no glowing blob in any facing (glow pixels 0, 0, 7, 1; blobs of 12 px or more: 0).
- **The two red Kludged pictures** (east, north): one tie repair each. East: the two loose wire twists on the lamp post
  are gone; the twine round the computer box runs to the deck rail. North: the cloth round the monitor is knotted to
  the right deck rail. The old pictures stay as `smelter_grades/pictures/Smelter_Kludged_<east|north>_before_ties2.png`.

Files (`src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_lights/`): `bases/*_cold.png`,
`layers/*_fire.png`, `working/Smelter_Kludged_*_working.png`, `zones/*_zone.png`, `check.json`, `accepted.json` (fit
of each edit), `judge/lights_r1.json`, `judge/lights_repair_r2.json`, the tool `lights.py`. Raw edits:
`D:\ClaudeWork\rimmandrake\art\smelter_lights_2026-11-30\raw\`.

## The check, by program (`lights.py check`, `check.json`)

`rebuilds`: cold plus layer gives the working picture (no more than 16 pixels over 6 levels of 255). `in_place`:
outside the zone the cold picture equals the lit picture. `small_zone`: the zone holds no more than 0.35 of the machine.

| pair | rebuild max | px over 6 | outside zone max | zone share | glow blobs read in cold | verdict |
|---|---|---|---|---|---|---|
| Kludged south | 7.2 | 1 | 0 | 0.091 | 0 | PASS |
| Kludged east | 3.0 | 0 | 0 | 0.155 | 13 | PASS |
| Kludged north | 3.0 | 0 | 0 | 0.130 | 4 | PASS |
| Kludged west | 3.5 | 0 | 0 | 0.085 | 1 | PASS |
| Refurbished south | 4.3 | 0 | 0 | 0.161 | 3 | PASS |
| Refurbished east | 5.0 | 0 | 0 | 0.236 | 0 | PASS |
| Refurbished north | 5.4 | 0 | 0 | 0.154 | 0 | PASS |
| Refurbished west | 4.8 | 0 | 0 | 0.167 | 0 | PASS |
| Pristine south | 4.2 | 0 | 0 | 0.187 | 0 | PASS |
| Pristine east | 5.0 | 0 | 0 | 0.198 | 2 | PASS |
| Pristine north | 5.2 | 0 | 0 | 0.156 | 3 | PASS |
| Pristine west | 3.4 | 0 | 0 | 0.191 | 0 | PASS |

`lights.py selftest`: green on the real pair (Kludged south); red on a planted moved part (outside-zone difference
181), a planted missing flame (rebuild max 224) and a planted redrawn base (zone share 1.0).

"Glow blobs read in cold" is a reading, not a gate. On Kludged east, by eye, those blobs are the hazard stripe's
yellow paint, the orange cable and rust that the edit re-rendered. Bright paint and a lamp left lit have the same
pixels, so the program cannot decide "every light is off"; the blind judge decides it. The first version of the check
had that test as a gate; it went red on paint, and it was removed from the gate in this run.

## The blind judge (Opus, `runner.call_claude`, drew nothing)

Round 1 (`judge/lights_r1.json`), one look at each new picture:

- Tie repairs: Kludged east KEEP (6 ties, each "holds"; the rope round the screen box now lashes it to the bottom
  rail); Kludged north KEEP (6 ties, each "holds"; the rope ends in a knot on the deck's right side rail).
- Cold pictures: 10 KEEP (same machine, reads cold). Kludged east and Kludged north REDO: "the three LED strips along
  the top edge stay light blue and read as glowing"; "the three cyan LED strips down the left side are as bright as in
  the working picture".
- Kludged working pictures: south, east, north, west KEEP (reads as fire: YES; malfunctioning: YES; same machine: YES).

Repair: the cyan strips of the two refused cold pictures darkened by program to dark glass, at the strips that the
working picture shows lit (`lights.py douse`; 1078 and 474 strip pixels); the layers made again; check PASS.

Round 2 (`judge/lights_repair_r2.json`), the one repair look: Kludged east KEEP, Kludged north KEEP (same machine; reads
cold).

Polish (no action): the Kludged flames fill each opening like a flat patch, and a little spill of light on the ring's
rim would sell them as fire inside; in Kludged north cold, the two arrow lamps are a more saturated orange than in east
and could be darkened toward brown; the dead screen's faint bar outline could be dimmed.

## The suggested numbers for the later code (not bars)

The game would draw the layer with its alpha times a strength. A flicker gives each region (an opening, a wisp, a
lamp) its own strength; a pulse gives the whole machine one strength, because one power source drives it.

| character | grade | numbers |
|---|---|---|
| sputter | Kludged | level drifts between 0.35 and 1.0 every 0.6 s; noise 11 Hz, amplitude 0.25; drop-outs to 0 to 0.12, 0.8 a second, 0.05 to 0.4 s long; flares to 1.0 to 1.3, 0.3 a second, 0.1 to 0.3 s; a powered lamp browns out 0.15 a second |
| gutter | Kludged | level drifts between 0.1 and 1.0 every 2.2 s; noise 5 Hz, amplitude 0.15; drop-outs 0.25 a second, 0.5 to 1.5 s long; flares 0.12 a second, 0.2 to 0.5 s; lamp brown-outs 0.08 a second |
| heartbeat | Refurbished | hold 0.8; every 2.6 to 3.4 s a double pulse (two bumps 0.18 s wide, 0.28 s apart) up to 2.0, where the part over 1 is a hotter, whiter glow of the same openings |
| surge | Refurbished | hold 0.8; every 4 to 6 s a swell, 0.5 s up and 0.8 s down, to 2.0 |
| steady | Pristine | 1.0 |

Measured on the animation: Kludged flame pixels swing up to 104 levels of 255 between frames (1999 pixels over 40);
Refurbished up to 114 (9976 pixels over 40, the whole ring); Pristine 15 (none over 40). A first pulse of 0.88 to 1.0
swung only 36 and was too faint; it was raised.

## The tar refinery (FlowWorks)

Its approved Refurbished set (`tar_refinery_facings/pictures/TarRefinery_Repaired_<view>_lid.png`) and its other grades
hold lit lights: cyan glow bands on the tanks and the base rail, green LED dots, green gauge screens; Kludged also a lit
amber lamp and drawn smoke. Wrecked holds none (glow blobs 0 in all four facings). Not redrawn in this run.

## Reading of the record

The run reads his words as the Conductor did: the rule binds all object art; the lit pictures stay as the suggestion;
the behaviour is on the next-version list (Wrecked Machines 0.2.0), and 0.1.0 does not change.
