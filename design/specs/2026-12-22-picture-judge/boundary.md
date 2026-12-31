# BOUNDARY: Codex draws pictures, and another provider judges them, Design Version 0.1.0

Line: `RIMMANDRAKE_CODEX_DRAWS_PICTURES_ONLY_REFUSE_PICTURE_JUDGING`, written 2026-12-22, from the user's order
S20261222T175228Z-733c: "PleasE ONLY use Codex for art, ok? It's really low." Before it, each picture judge of the art
pipeline named its own question `--kind art`, and the art-only stop let it through.

Code: `src/RimMandrake/rimflow/codex_art_only.py` (the one decision of what counts as art),
`src/RimMandrake/Utils/picture_judge.py` (the door for a question about pictures). Callers of the door: `canon_check.py`,
`art_eval/runner.py`, `art_eval/race.py`, `art/people_art_rounds.py`. Tests:
`src/RimMandrake/rimflow/selftest_codex_art_only.py` (with its mutants) and `src/RimMandrake/Utils/selftest_picture_judge.py`,
each `t_` function one promise by name. No test asks a live model.

## ACCEPTS

- **a-door-name.** `ask` (a question, text comes back), `image` (a picture comes back), `listen` (sound files are handed to the
  model), `agent` (a Codex agent in a folder).
  A caller that names no door is read as `ask`.
- **a-question-with-pictures.** One question and one or more picture files (png, jpg, jpeg, webp, gif, bmp).

## PROMISES of codex_art_only.py

While a stop on Codex lets only `art` through:

- **the-door-decides.** A question (`ask`) is never art or audio, whatever kind its caller names. The `image` door is always art, the
  `listen` door always audio.
- **each-provider-reads-its-own-stop.** A stop of Codex holds no Gemini job, and a stop of Gemini no Codex job; `./acct can-use agy`
  reads Gemini's.
- **a-judging-title-is-no-drawing.** An `agent` job or a launch named `art` whose title or item asks for a judgement, and for
  no drawing, does not pass.
- **an-unread-stop-refuses-a-question.** When the control store cannot be read, a question is refused and a drawing goes.

## PROMISES of picture_judge.py

- **gemini-first.** Gemini is asked first when the account plan gives it room.
- **claude-when-no-room.** With no room for Gemini, Claude is asked, and the answer says why Gemini was passed over.
- **claude-when-gemini-fails.** A Gemini call that gives no answer goes to Claude, with the cause kept.
- **no-judge-is-no-verdict.** When neither answers, `NotJudged` is raised (command: exit 5, no answer file left).
- **a-missing-picture-asks-nobody.** A picture path with no file is refused before any judge is asked.
- **pictures-in-order.** The judge sees the pictures and nothing else, named in the order given. The question to Gemini
  begins with the title `Picture check, judging: <first picture> and N more`; it never carries the caller's job name,
  which can say what a blind judge must not know.
- **gemini-over-ssh.** A machine without `agy` asks through the host that holds it, and removes the room after.
- **room-from-the-agy-host.** Gemini's room is read on the host that holds its meter; an unread meter is neither yes nor no.
- **never-codex.** No Codex door is loaded.
- **the-record-names-its-judge.** A canon grade and an art-eval second look record the provider and the model.
- **callers-record-not-run.** With no judge, `canon_check` stores an error and no verdict, and art-eval HOLDs the picture.

## LIMITS

- `codex_art_only.judging` reads the first words of a title. An `agent` job whose title does not say that it judges passes as
  art when its caller names it so. No program of the pipeline starts such a job today.
- The canon grade is advice. On 32 pictures that the user had ruled (2026-12-22), Gemini failed 6 of 16 rejects and 8 of 15
  graded keeps; Codex's stored grades had failed 2 of 16 and 8 of 16. Neither grade separates a keep from a reject. Redo:
  `canon_check_validate.py plan`, `run`, `table`.
- The names `gpt` in the art-eval record, prompt file and schema are kept so that old records still read. They mean the
  second look, whoever gave it.

## DOES NOT SURVIVE

- `canon_check.codex_vision`, `-m`, `--effort`, `artpiped --canon-model`, `runner.call_gpt` and `SECOND_LOOK_RULE`.
