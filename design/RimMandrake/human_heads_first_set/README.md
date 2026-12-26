# The first set of painted human parts (Dec 23 2026)

**REJECTED by the user, 2026-12-25 9:45 PM PST:** "Those images of human heads were embarassing. Work with facial animation right now only, and stop this
art generation by itself. IT's not useful." Install none of these parts, and draw no more. The sheet of the first set asks nothing any more. Text below this
line that waits for a pick is out of date.

42 greyscale pictures on the 512 x 512 head canvas, cut, levelled and fitted by `src/RimMandrake/Utils/art/human_heads.py build`:
4 heads, 6 hairs, 2 beards, 2 moustaches, 2 makeups (`parts/`). They are not installed in any mod: he picks first, on the sheet
`human_first_set_sheet_2026-12-23`. How to paint, colour and stack them: `~/hansolo/concepts/Faces/HUMAN_ART.md`.
The raw paintings are in the art queue on Archmagi, `artpipe/_artsrc/human_<part>_v<round>_<view>/`.
`parts/seats.json`: how well each layer stands on its head (1.0 = exactly). `questions.json`: the text of the phone page.

`parts_more/` (Dec 25 2026): the rest of the set, drawn with the same rules, on the same canvas and fitted the same way: 11 heads,
11 hairs, 7 beards, 1 moustache and 10 makeups. A second judge passed each part on its head in all its views. They are not installed in a
mod either: his pick on the sheet of the first set decides the style for these too. The undercut (`hair_undercut`) was refused three times and
is not here. Marks that are on one side of the face are on the person's right side, the side that the game's right-facing view shows.
Rebuild both sets with `python3 src/RimMandrake/Utils/art/human_heads.py build`; the round of each picture is in `ROUNDS` of that file.
