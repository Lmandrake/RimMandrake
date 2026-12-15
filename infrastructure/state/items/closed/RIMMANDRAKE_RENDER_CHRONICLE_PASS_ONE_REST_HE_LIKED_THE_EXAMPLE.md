# Chronicle pass 1: spans 01–05 and 07 delivered

## completed work
Spans 01–05 and 07 are complete on origin/main. Each span has `reading.md`, `prompt.md`, and a verified, fully decoded
1536×1024 `frame.png`, delivered by a distinct Codex session:

| span | landed commit |
|---|---|
| 01 | `4af4c242986e3e82d4f4d4a743a190bc1a055a32` |
| 02 | `bac5ad069f61a75eb47e9fc297a10830312427e4` |
| 03 | `b29607272cb01774ad6918823cb6c2dca09d0bf2` |
| 04 | `d7875187a0c5bb3f5f4a1ecee1cdd3218f3b7961` |
| 05 | `b39208d3d51a9be046e3960bfd4c10c50c59e0a8` |
| 07 | `f529a1240da50d3079163a5f085d8210bb085943` |

On 2026-12-15, a fresh origin/main read at `1b523b3931583dedd6b245c095703cdfdd84ebfd` found all
456 span 07 Gemini rating files. Codex job `5285463baab149c1bc0b2d5f316b97e2` then independently read span 07's
material, saved its interpretation and exact prompt, generated the picture with built-in imagegen, and landed
the three files. This session viewed no other span's picture. The other completed spans remain byte-for-byte
unchanged. Span 06 is unchanged and pass 2 has not started.

The acceptance reading is `observed/chronicle/2026-12-15-pass1-job-5285463b.json`: the five original span
folders retain their fifteen deliverables, and span 07 has its three deliverables. All six required PNGs
verify and fully decode. The new span 07 delivery check was RED at
`1b523b3931583dedd6b245c095703cdfdd84ebfd` and GREEN at
`f529a1240da50d3079163a5f085d8210bb085943`.

A blind Gemini reader visually inspected only the common brief and span 07 frame and found no concrete
conflict with the user's words. The review is `observed/chronicle/2026-12-15-span07-blind-read.md`;
its scope excludes record fidelity and cross-picture consistency. The user's look still decides taste.

NEXT: none; all rendering in this ticket is delivered. Pass 2 and spans 08–10 remain outside this ticket.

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
