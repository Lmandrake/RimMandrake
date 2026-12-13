# The chronicle as pictures: the task for Codex

The Conductor conveys this task. Codex reads the material, decides what to draw, writes its own picture prompts and
makes the pictures. The Conductor chooses nothing about the pictures.

## The user's words (2026-12-13)

"Make a series of related images that capture in beautiful artistic rendering what we were working on together.
Portray yourself as you deem appropriate for your behavior, typical voice, topics of interest, and radiated sentiment.
Portray us similarly. In the background, show the kinds of things we worked on together rendered artistically in any
format or style you find appropriate. You have full artistic freedom to capture the content of these logs. Provide
the instructions and the material to CODEX to do this: you are merely the conveyor of the task, CODEX is the
interpreter and art renderer that will prompt itself. Initially, ask it to render each of the two-week periods
separately. Then at the end, show all of the renders and material back to CODEX and ask it to produce a unified set
with a best-representation for itself and for us repeating between the frames in terms of appearance, though the
mood, sentiment, etc. can of course change depending on each period's content."

## Who is in the pictures

- The user, Mandrake: the person who directs the project, at the keyboard or on a phone.
- The agents that worked with the user: Claude in each span, and from the span where the record shows them, Codex
  (GPT) and Gemini. Each agent's look is yours to choose from how the record shows that agent behaves and speaks.
  You draw yourself as you choose.

## The material, one folder for each two-week span

`chronicle/record/spans/<NN>_<first day>_<last day>/` holds the counted record of the span (`counts.json`: commits,
files, mods, sessions, hours of the day, machines, accounts, model vendors, tokens) and, after the full scan, the
rated records of the span (topics, the four moods, the shares of kinds of work, who was present, quoted examples).
A value that reads UNMEASURED or INFERRED is that: do not draw a missing value as a fact.
`chronicle/record/FORM.md` says what each rated field means.

## Pass 1: one picture for each span, each made alone

For each span folder, in a separate run that reads only that span's material:
1. Read the span's material. Write `chronicle/art/pass1/<NN>/reading.md`: what you take the span to be about, its
   mood, and what you chose to show, in your own words.
2. Write your own picture prompt to `chronicle/art/pass1/<NN>/prompt.md`.
3. Make the picture: `chronicle/art/pass1/<NN>/frame.png`.

## Pass 2: the unified set

One run reads all the material again and looks at every pass 1 picture. It chooses one best look for itself, one
for each other agent and one for the user, and keeps each look the same in every frame. Mood, light, setting and
background change with each span's content. It writes `chronicle/art/pass2/characters.md` (each look and why), then
for each span `chronicle/art/pass2/<NN>/prompt.md` and `chronicle/art/pass2/<NN>/frame.png`.

## What binds the pictures

- The repo is public. Draw no real person's face from a photograph, no real name as text, no account id, and no
  logo or trade dress of a company.
- The game is RimWorld modding of a desert world of our own; draw our own creatures, machines and maps, not another
  work's characters.
- Keep every prompt and every picture: the set will be rendered again later with other intentions.
