# RIMMANDRAKE_RENDER_CHRONICLE_EXAMPLE_PICTURE_SPAN_SIX_FIRST

## what
One example picture of the chronicle, for the user to look at before the whole set is made. Codex does pass 1 of
`chronicle/art/BRIEF_FOR_CODEX.md` for ONE span only: span 06 (2026-10-14 to 2026-10-27).

## why
The user wants one example first, to see that his words reach the picture correctly, before the large spend of
the full scan and the full set. Span 06 is fully rated (111 of 111 records, read 2026-12-13 10:40 PM PST); span 05
(47 of 47) is the other fully rated span.

## the task, for Codex
1. Read `chronicle/art/BRIEF_FOR_CODEX.md` whole. The user's words in it are the task; you are the interpreter and
   the renderer, and you write your own picture prompt.
2. The material of span 06:
   - `chronicle/record/spans/06_2026-10-14_2026-10-27/` (`counts.json`, `pictures.txt`);
   - the rated records of the span: in `chronicle/record/full_scan/pool.json` take each record whose `span` is 6;
     its rating is `chronicle/record/full_scan/gemini/<id>.json` (and `gpt/<id>.json` where one exists);
   - `chronicle/record/FORM.md` says what each rated field means.
   A value that reads UNMEASURED or INFERRED is that: do not draw a missing value as a fact.
3. Write `chronicle/art/pass1/06/reading.md`, then `chronicle/art/pass1/06/prompt.md`, then make the picture:
   `chronicle/art/pass1/06/frame.png`.
4. Obey the brief's section "What binds the pictures".
5. Land the three files with `./publish`. Do not start pass 2 and do not render another span.

## acceptance
`git ls-tree -r --name-only origin/main chronicle/art/pass1/06` lists `reading.md`, `prompt.md` and `frame.png`;
`frame.png` opens as a picture. RED before the work: the folder does not exist.

## after
The Conductor looks at the picture, has a fresh judge read it against the user's words, and shows it to the user
in front. The user's look decides whether the wording of the brief changes before the other spans are made.
