# The sound roster's record

Written by `./sound` only (`./sound help`). Design and promises: `design/specs/2026-12-19-sound-roster/boundary.md`.
`needs/<id>.json` is one SoundDef the game plays or must play; `samples.jsonl` is every sample, by sha256; `decisions/`
holds the decisions files that `./sound enact` applied. The audio bytes are in `<data root>/soundstore` (canonical on
Archmagi, `D:\ClaudeWork\rimmandrake\soundstore`; `./sound sync <host>:<path>` copies them to another machine).

The listening trial (72 clips in six minutes, one key) is `src/RimMandrake/Utils/sound/trial.py`; its promises stand in
`design/specs/2026-12-30-sound-trial/boundary.md`.
