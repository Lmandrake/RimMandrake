# The rest of the chronicle's pass 1 pictures: one for each two-week span, each made alone

## why
The user saw the example (span 06, `chronicle/art/pass1/06/frame.png`) on 2026-12-14 and ordered the rest:
"Produce the rest of the chronicle pictures. That was interesting." The task and the user's first words are in
`chronicle/art/BRIEF_FOR_CODEX.md`. Codex is the interpreter and the renderer and writes its own prompts; the Conductor
chooses nothing about the pictures.

## the task, for Codex
1. Read `chronicle/art/BRIEF_FOR_CODEX.md` whole and
   `infrastructure/state/items/closed/RIMMANDRAKE_RENDER_CHRONICLE_EXAMPLE_PICTURE_SPAN_SIX_FIRST.md` (how span 06 was done).
2. Pass 1 for each span below, each in a separate run of your own that reads only that span's material and no other
   span's picture: `chronicle/art/pass1/<NN>/reading.md`, then `prompt.md`, then `frame.png`. You orchestrate the runs.
   - Spans 01, 02, 03, 04: the material is the counted record of the span
     (`chronicle/record/spans/<NN>_*/counts.json`, `pictures.txt`). No conversation record of these spans is in
     `chronicle/record/full_scan/pool.json` (read 2026-12-14: the pool holds spans 5 to 10 only). Say in `reading.md`
     that the span has no rated conversation; do not draw a missing value as a fact.
   - Span 05: fully rated (47 of 47 records in `full_scan/gemini/`, 5 in `full_scan/gpt/`).
   - Span 07: 365 of 456 records rated on 2026-12-14 7:50 AM PST. Make its picture when every record of span 7 in
     `pool.json` has its `full_scan/gemini/<id>.json`; if that is not so when the other spans are done, leave span 07
     and say so in the result.
   - Spans 08, 09, 10: not rated yet (0 of 3,612). They are NOT in this ticket.
3. Obey the brief's section "What binds the pictures". Keep every prompt and every picture.
4. Land each span's three files with `./publish` as that span is done. Do not start pass 2.

## acceptance test
Acceptance test: `for n in 01 02 03 04 05; do git ls-tree -r --name-only origin/main chronicle/art/pass1/$n; done` lists
`reading.md`, `prompt.md` and `frame.png` for each of the five spans, and each `frame.png` opens as a picture
(`python3 -c "from PIL import Image; Image.open(p).verify()"`). RED before the work: only `pass1/06` exists.

## after
The Conductor looks at each picture, has a fresh judge read it against the user's words, and sends each to the user's
phone as one image.
