# Chronicle pass 1: spans 01–05 delivered; span 07 awaits complete ratings

## remaining work
Spans 01–05 are complete on origin/main. Each span has `reading.md`, `prompt.md`, and a verified, fully decoded
1536×1024 `frame.png`, delivered by a distinct Codex session:

| span | landed commit |
|---|---|
| 01 | `4af4c242986e3e82d4f4d4a743a190bc1a055a32` |
| 02 | `bac5ad069f61a75eb47e9fc297a10830312427e4` |
| 03 | `b29607272cb01774ad6918823cb6c2dca09d0bf2` |
| 04 | `d7875187a0c5bb3f5f4a1ecee1cdd3218f3b7961` |
| 05 | `b39208d3d51a9be046e3960bfd4c10c50c59e0a8` |

The only remaining render is span 07. On 2026-12-15, the span 07 pool contains 456 records; 429 Gemini rating
files exist and 27 are missing, both on origin/main and in the working clone. The current acceptance reading is
`observed/chronicle/2026-12-14-pass1-acceptance.json`. Recheck the rating files against
the pool before starting the span 07 run. Preserve the completed pictures and prompts. The span 07 run reads
only span 07 material and the shared brief; it reads no other span's picture. Pass 2 remains outside this ticket.

NEXT: Codex renders span 07 in one separate run after every span 07 record in `chronicle/record/full_scan/pool.json`
has its `chronicle/record/full_scan/gemini/<id>.json`. If ratings remain incomplete, leave span 07 unrendered.

## why
The user saw the example (span 06, `chronicle/art/pass1/06/frame.png`) on 2026-12-14 and ordered the rest:
"Produce the rest of the chronicle pictures. That was interesting." The task and the user's first words are in
`chronicle/art/BRIEF_FOR_CODEX.md`. Codex is the interpreter and the renderer and writes its own prompts; the Conductor
chooses nothing about the pictures.

## rendering contract, for Codex
1. Read `chronicle/art/BRIEF_FOR_CODEX.md` whole and
   `infrastructure/state/items/closed/RIMMANDRAKE_RENDER_CHRONICLE_EXAMPLE_PICTURE_SPAN_SIX_FIRST.md` (how span 06 was done).
2. Make each unfinished span in a separate Codex run. Each run reads only that span's material and no other span's picture.
   Write `chronicle/art/pass1/<NN>/reading.md`, then `prompt.md`, then `frame.png`. Codex orchestrates the runs.
   - Spans 01, 02, 03, 04: the material is the counted record of the span
     (`chronicle/record/spans/<NN>_*/counts.json`, `pictures.txt`). No conversation record of these spans is in
     `chronicle/record/full_scan/pool.json` (read 2026-12-14: the pool holds spans 5 to 10 only). Say in `reading.md`
     that the span has no rated conversation; do not draw a missing value as a fact.
   - Span 05: fully rated (47 of 47 records in `full_scan/gemini/`, 5 in `full_scan/gpt/`).
   - Span 07: 365 of 456 records rated on 2026-12-14 7:50 AM PST. Make its picture when every record of span 7 in
     `pool.json` has its `full_scan/gemini/<id>.json`; if that is not so when the other spans are done, leave span 07
     and say so in the result.
   - Spans 08, 09, 10: not rated yet (0 of 3,612). Spans 08–10 are outside this ticket.
3. Obey the brief's section "What binds the pictures". Keep every prompt and every picture.
4. Land each span's three files with `./publish` as that span is done. Do not start pass 2.

## acceptance test
Acceptance test: `for n in 01 02 03 04 05; do git ls-tree -r --name-only origin/main chronicle/art/pass1/$n; done` lists
`reading.md`, `prompt.md` and `frame.png` for each of the five spans, and each `frame.png` opens as a picture
(`python3 -c "from PIL import Image; Image.open(p).verify()"`). RED before the work: only `pass1/06` exists.

## after
The Conductor looks at each picture, has a fresh judge read it against the user's words, and sends each to the user's
phone as one image.
