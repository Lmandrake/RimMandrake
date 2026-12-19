# BOUNDARY: the sound roster (`./sound`), Design Version 0.1.0

Code: `src/RimMandrake/Utils/sound/roster.py` (the library and the CLI), `sound` (the wrapper at the repo root).
Tests: `src/RimMandrake/Utils/sound/selftest_sound_roster.py`. Data: `infrastructure/sound/`.
Written 2026-12-19 by the direct line `RIMMANDRAKE_BUILD_SOUND_ROSTER_MASTER_DATABASE_LIKE_ART`.

The owner's order, 2026-12-19 1:22 PM PST, word for word: "what we really need though is a master system like our art
has: a roster of everything we actually need, with all the relevant samples for each available and the official locked
in one (so far) that plays in the game. Please create that official database at this time as a determistic Python
system with official, well designed, documented API that makes it fast, clear, and simple for an agent to add/remove a
sound to a need's ensemble of possibilities, lock one in for the official game and publish it without agentic
assistance as simply and swiftly as possible, etc." In the same message he ruled that samples we own (blasters and the
rest) are used as-is, that new sounds are generated only when we need more, and that a generator may remix any sample we
own.

The roster measures itself by four things he named: the tokens an agent spends to change the game's sound, how fast a
need's sounds can be heard, how fast a new official sound is locked, and ease of use.

## The words of the roster

- A **need** is one SoundDef that the game plays or must play. Its id is that SoundDef's `defName`
  (`RSW_Pawn_Bantha_Call`). An agent already knows the defName, so there is one name for one thing.
- A **sample** is one audio file, named by the sha256 of its bytes (the CLI prints the first 8 hex digits and takes any
  unique prefix of 6 or more). A packed vanilla clip has no bytes we can hash; it is the sample
  `vanilla:clip:<clipPath>` or `vanilla:folder:<clipFolderPath>`.
- The **candidates** of a need are the samples that may play for it (its ensemble).
- The **lock** of a need is the official set: the candidates that the game plays. It is usually one sample; several
  samples are a variation set, and the game picks one of them at random each time (one grain per sample). The lock is
  kept sorted: order means nothing to the game.
- The **home** of a need says who wrote its SoundDef. `roster`: `./sound publish` writes the def. `hand`: a
  hand-written def in the mod plays it; when the lock differs from what that def plays, publish writes a patch that
  replaces the def's grains, so a lock reaches the game whatever the home. The roster never edits a hand-written file.

## The store

The record is text in git, sorted and diff-friendly. Candidate audio is outside git; a published clip is in the mod, in
git, as every mod's audio is.

| Path | Holds |
|---|---|
| `infrastructure/sound/needs/<id>.json` | one need: `schema` (1), `id`, `was` (old ids), `family`, `kind` (`oneshot`, `loop` or `song`), `mod` (repo path of the mod folder, or `""`), `home`, `desc`, `ref` (the design line that asks for it), `params` (SoundDef and first-layer fields that differ from the kind's defaults, as `a~b` for a range), `cands`, `lock`, `lock_by` |
| `infrastructure/sound/samples.jsonl` | one sample per line, sorted by id: `id`, `ext`, `name`, `origin` (`owned`, `remix`, `generated` or `vanilla`), `from` (parent sample ids of a remix), `rights` (a free tag for a later release audit: `ripped`, `donor`, `ours`, `library`, `game`), `source` (where the bytes came from), `dur`, `rate`, `ch`, `bytes`, `note` |
| `infrastructure/sound/decisions/<sha12>.json` | a copy of each decisions file that `enact` applied; `lock_by.sheet` names it |
| `<data root>/soundstore/<id[:2]>/<id>.<ext>` | the bytes of each sample (`rmpaths.py`; `$SOUNDSTORE` overrides). Canonical on Archmagi; `./sound sync <host>:<path>` fills another machine's store |

One file per need means two clones that change two needs never conflict. `samples.jsonl` merges with `merge=union`
(`.gitattributes`); a sample that a union left on two lines is folded into one record (a field filled on either line is
kept; when both fill it, the later line wins), and the next write keeps one line. History is git: `./sound log <need>`
prints the commits of that need's file (`--follow`, so a `need mv` keeps it). `lock_by` keeps the authority of the
current lock, one field per kind (`owner_said`, `by_card`, `per_ruling`, `sheet`, `why`), with `at` (`$SOUND_NOW`
fixes it in tests).

`origin` is how the sound was made, not who owns it: `owned` is an authentic sample used as-is (a recording, a game or
film sound, a library clip, a donor mod's clip, the owner's voice takes); `remix` is made from owned samples; `generated`
is synthesized; `vanilla` is a packed game clip.

## The verbs

`./sound help` prints them (the docstring of `roster.py`). The common path is two commands: `./sound show NEED` to see
the candidates, and `./sound lock NEED <sample or file> --why "..." --publish`. `lock` takes a file or a sample that is
not yet a candidate and makes it one first. `--publish` writes every mod at once; `--deploy` also copies the changed
mods into the game (`deploy_custom_mods.py --mod <Mod> --apply`; commit first, so a deleted clip leaves the game too).
Landing stays `./publish <paths>`; publish prints the line to run.

The owner's path without an agent: `./sound page` writes a page; he listens, picks one radio button per need and
presses "Save decisions"; `./sound enact <file> --publish --deploy` locks and publishes the picks.

**Status** of a need, derived each time and never stored: `EMPTY` no candidate; `OPEN` candidates and no lock;
`UNPUBLISHED` the mod does not yet hold what publish would write for the lock; `STANDIN` the lock is vanilla clips
only; `LOCKED` the lock holds our own files.

## What publish writes

Publish always plans the whole roster (every mod that a need names or that holds roster output), so a need moved to
another mod, renamed or removed leaves no file behind. For each need with a `mod`, a lock and `kind` `oneshot` or
`loop`:

- each locked file sample at `<mod>/Sounds/SoundRoster/<id>/<id>_<sha8>.<ext>`;
- a `roster` need: its SoundDef in `<mod>/Defs/SoundDefs/SoundRoster/<id>.xml`, one `AudioGrain_Clip` per locked
  sample (`vanilla:folder:` becomes `AudioGrain_Folder`), the kind's defaults, then `params`;
- a `hand` need whose lock differs from what its hand-written def plays: `<mod>/Patches/SoundRoster/<id>.xml`, a
  `PatchOperationReplace` of `Defs/SoundDef[defName="<id>"]/subSounds/li/grains`. A `hand` need whose def already plays
  the lock gets no file.

Publish owns `Sounds/SoundRoster/`, `Defs/SoundDefs/SoundRoster/` and `Patches/SoundRoster/` in every mod and nothing
else: a file there that the plan does not name is deleted (paths compared without case, as Windows does). Without
`--apply` it writes nothing and prints what it would change. `kind: song` needs are recorded and listened to, and
publish prints `SKIP` for them (SongDefs are not written in 0.1.0).

## ACCEPTS (the only inputs the roster is built for)

- **one-writer-per-clone.** One `./sound` command at a time in one clone. Two clones may write at once.
- **audio-files.** `.wav`, `.ogg` and `.mp3` (what RimWorld loads as a clip). Other files are refused by name.
- **plain-need-ids.** A need id is a defName: letters, digits, `_` and `-` (Armoury ships defNames with `-`).
- **ffprobe-or-wave.** `dur`, `rate` and `ch` come from `ffprobe` when it is on PATH, else from Python's `wave` for a
  `.wav`; otherwise they are `null` (not read), never 0.

## PROMISES

- **deterministic-record.** The same commands with the same `$SOUND_NOW` give byte-identical files: keys sorted, `cands`
  and `lock` sorted, one need per file, one sample per line, sorted by id.
- **content-addressed.** A sample's id is the sha256 of its bytes. Adding the same bytes twice, under any name, gives
  one sample. The bytes go to `soundstore/<id[:2]>/<id>.<ext>`.
- **new-file-names-origin.** A file not yet in the roster is registered only with `--origin owned|remix|generated`;
  without it the command is refused with one line that names the fix, and nothing is written.
- **lock-adds-candidate.** `lock` of a file or of a known sample that is not a candidate adds it as a candidate, then
  locks it, in one command.
- **lock-records-authority.** A lock writes `lock_by` with `at` and every authority field that was given. A lock
  given no authority field is not refused; it records `why: "none given"`.
- **rm-keeps-sample.** `rm` takes a sample off one need (and off its lock); the sample stays in `samples.jsonl` and in
  the store, and the other needs keep it.
- **mv-keeps-history.** `need mv OLD NEW` moves the need file, records OLD in `was`, and `show OLD` still finds it.
- **case-clash-refused.** A new need id that differs from an existing one only by case is refused.
- **status-derived.** `ls` and `show` print `EMPTY`, `OPEN`, `UNPUBLISHED`, `STANDIN` or `LOCKED` from the record and
  the mod's files, never from a stored field.
- **terse-output.** `ls` prints one line per need and one count line; `show` one line for the need and one per
  candidate; a write prints one line per need changed.
- **publish-writes-the-lock.** `publish --apply` writes each locked file and the def file of each `roster` need, as in
  "What publish writes", and a second run changes nothing.
- **publish-patches-hand.** A `hand` need locked to other samples than its hand-written def plays gets a patch file
  and its clips; locked back to what the def plays, publish deletes them. The hand-written file is never changed.
- **publish-deletes-unowned.** `publish --apply` deletes a file under the three owned folders that the plan does not
  name, also for a need that was removed, renamed or moved to another mod. It touches no other file.
- **publish-dry-run-writes-nothing.** `publish` without `--apply` changes no file.
- **publish-refuses-clash.** A `roster` need whose defName is defined in a hand-written SoundDef under `src/` is not
  written; publish names it `CLASH <id> <file>` and exits 1. The other needs are still written.
- **no-bytes-named.** A locked sample whose bytes are in neither the store nor the mod's published file is named
  `NOBYTES <id> <sample>`; that need's files are left as they are and publish exits 1.
- **no-media-named.** In a clone that holds no media (git tracks audio of the mod that is not on disk), the mod is named
  once, `NOMEDIA <mod>`, its `hand` needs' files are left as they are, and publish exits 1; publish never reads a
  missing clip as a vanilla clip.
- **check-finds-faults.** `check` names a lock not among the candidates, a candidate with no sample record, a need file
  whose name is not its id, every line publish would print as a fault, and every file publish would write or delete
  (`UNPUBLISHED`, `STRAY`); samples with no bytes in this store are counted, not listed. Exit 0 when it names nothing.
- **union-duplicate-folds.** A sample id on two lines of `samples.jsonl` (a union merge) reads as one record, and the
  next write keeps one line.
- **scan-defs-imports.** `scan-defs DIR` reads every SoundDef under `DIR/Defs`, resolves each clip to a file under
  `DIR/Sounds` (case ignored, in the path and in the grain class; a folder grain gives every file under it) or else to `vanilla:`, and makes or updates the
  need: the clips become candidates. For a `hand` need of that mod with no lock, the lock becomes the clips the def
  plays today. A second scan changes nothing.
- **page-plays-from-a-file.** `page` writes `soundstore/pages/<name>.html`. Every audio source in it is a relative path
  to a regular file inside `soundstore/`, so the page plays when opened as a file on Windows or from
  `\\wsl.localhost`, and when served.
- **enact-applies-picks.** `enact` copies the decisions file to `infrastructure/sound/decisions/`, locks each need picked
  in it with `lock_by.sheet` naming that copy, and leaves needs with no pick alone.

## DOES NOT SURVIVE (not promised)

- **hand-edit-of-generated.** A hand edit of a file in the three owned `SoundRoster/` folders is overwritten by
  the next publish; `check` names the difference first.
- **layered-hand-def.** A hand-written def with several subSounds is not patched: publish names it `LAYERED`. The
  roster models one layer; `scan-defs` takes every layer's clips as candidates and the first layer's fields as params.
- **inheritance.** `ParentName` inheritance and patches made by other files are not followed when reading a hand def.
- **def-names-outside-src.** `CLASH` looks only at hand-written defs under `src/`; a name that vanilla, a DLC or another
  loaded mod defines is found at game load, not here.
- **vanilla-on-the-page.** A vanilla clip has no bytes in the store, so the page cannot play it beside its
  replacements.
- **two-clones-deploying.** A clone that has not pulled can deploy older files over newer ones; deploy from a clone at
  origin/main.
- **store-on-one-machine.** The bytes live in one machine's store. A command that needs bytes another machine holds
  says `NOBYTES` until `./sound sync HOST` has run.
- **wiring.** A published SoundDef plays only where a def or C# names it. The roster does not wire events; `ref`
  records where a design asks for the sound.
