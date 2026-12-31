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
| `<data root>/soundstore/<id[:2]>/<id>.<ext>` | the bytes of each sample (`rmpaths.py`; `$SOUNDSTORE` overrides). Canonical on Archmagi; `./sound sync <host>:<path>` fills another machine's store (bytes only: pages, their decisions and records stay on the machine that serves them) |
| `<store>/<name>.html`, `.decisions.json`, `.prereview.json` | a listening sheet, the owner's marks on it, and its pre-review record (`./sound page`) |
| `<store>/decoded.json` | each sample's result when headless Chromium played it (kept by sample id, so it never goes stale) |
| `<store>/listen/<id>.wav`, `<store>/listen/vanilla/` | a 16-bit PCM copy of an ADPCM WAV, and copies of the game's vanilla clips, for the page only; the game always plays the original |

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

The owner's path: `./sound page [--family F]` writes a listening sheet on the review-sheets template and prints the
`serve_gated.py` line that serves it (the non-art route; every mark saves into `<name>.decisions.json` as he clicks, and a
copy opened as a file refuses marks: `sheet_live_guard.py`, owner 2026-10-31). He plays each candidate and marks
**Lock** or **Not this one**; `./sound enact <store>/<name>.decisions.json --publish --deploy` locks and publishes the
marks.

**Status** of a need, derived each time and never stored: `EMPTY` no candidate; `OPEN` candidates and no lock;
`UNPUBLISHED` the mod does not yet hold what publish would write for the lock; `STANDIN` the lock is vanilla clips
only; `LOCKED` the lock holds our own files.

The verbs `verdict` and `noise`, the need field `noise=<kind>`, the sample field `heard` and the door that `add` and
`lock` pass have their own page: `design/specs/2026-12-31-clean-sound/boundary.md`.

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
- **left-out-media-is-published.** A file of the three owned folders that git keeps and a sparse checkout leaves off the
  disk (a slim clone) counts as there: `check`, `show` and `publish` compare a locked clip with git's own copy of it.
  A file there that the plan does not name cannot be deleted from such a clone: `publish` names it `NOT DELETED`, exits
  1, and says how to bring the media.
- **no-media-named.** In a clone that holds no media (git tracks audio of the mod that is not on disk), the mod is named
  once, `NOMEDIA <mod>`, its `hand` needs' files are left as they are, and publish exits 1; publish never reads a
  missing clip as a vanilla clip.
- **check-finds-faults.** `check` names a lock not among the candidates, a candidate with no sample record, a need file
  whose name is not its id, every line publish would print as a fault, and every file publish would write or delete
  (`UNPUBLISHED`, `STRAY`); samples with no bytes in this store are counted, not listed. Exit 0 when it names nothing.
- **union-duplicate-folds.** A sample id on two lines of `samples.jsonl` (a union merge) reads as one record, and the
  next write keeps one line.
- **samples-rewrite-keeps-its-mode.** A write of `samples.jsonl` keeps the file mode that the file had.
- **scan-defs-imports.** `scan-defs DIR` reads every SoundDef under `DIR/Defs`, resolves each clip to a file under
  `DIR/Sounds` (case ignored, in the path and in the grain class; a folder grain gives every file under it) or else to `vanilla:`, and makes or updates the
  need: the clips become candidates. For a `hand` need of that mod with no lock, the lock becomes the clips the def
  plays today. A second scan changes nothing.
- **page-plays-from-a-file.** `page` writes `<store>/<name>.html`: one row per candidate, grouped by need, the need's
  status, kind, mod, home and description on its first row, the sample locked today pre-marked Lock and marked LOCKED
  NOW. Every audio source is a relative path to a regular file inside the store (no symlink, no `..`), so the page
  plays when served by `serve_gated.py` (which serves the sheet's folder) and when opened as a file on Windows.
- **page-plays-vanilla-from-the-game.** A vanilla candidate plays from a copy of the game's own file, taken from the
  packs of the install (`$SOUND_GAME`, else `$RM_STEAMAPPS/common/RimWorld`): Core `Assets.zip` under
  `Resources/Sounds/`, then each DLC's `Data/<DLC>/Assets.zip` under `Sounds/`, the later pack winning, case ignored.
  The copy goes to `<store>/listen/vanilla/`. A folder sample gets one player per file (at most 12); a folder path
  that names one file is that file (1.7 Core's own `Tick_Tiny` is the folder grain `UI/TickTiny` over the single
  `UI/TickTiny.ogg`). A clip that no pack holds keeps no player and is flagged in the pre-review record.
- **page-says-what-plays-it.** A need with no `desc` shows on the page what under `src/` names it: `Played by
  <DefType> <defName> (<field>)` for each def or patch, `Played from C#: <file>` for a string or identifier in C# (a
  `DefOf` field), or a line that nothing under `src/` names it (vanilla or DLC code may play it by name). Its own
  `<defName>` and the roster's generated folders do not count. The line is derived each time and never written into the
  record.
- **page-is-servable.** The page passes `nonart_sheet.py check` with its decisions file, so `serve_gated.py` serves it.
  `page` makes `<name>.decisions.json` once and merges on every rebuild: a row the owner changed keeps his decision and
  note, an untouched row follows today's lock, a row no longer on the page goes (`GONE` names any of his that went).
- **page-looks-before-he-does.** Before writing the page, every candidate with bytes is played once by headless
  Chromium from a file page in the store. A candidate that does not play is dropped from the page and named in the
  pre-review record; an MS or IMA ADPCM WAV (which Chromium cannot play) gets a listen copy instead and is played
  through it. The record (`prereview.py` form; `--by`, else `seat:$RIMFLOW_SEAT`) says every row was played and that
  nobody listened. When the browser cannot look, `page` writes no record, prints `COULD NOT LOOK`, and exits 1, so the
  page is not served. Chromium needs `libasound` (Archmagi's WSL has none): it is taken from `$SOUND_BROWSER_LIBS` or
  `<data root>/browser_libs/usr/lib/x86_64-linux-gnu`.
- **listen-copy-decodes-adpcm.** `listen_copy` turns an MS ADPCM (format 2) or IMA ADPCM (format 0x11) WAV, mono or
  stereo, into 16-bit PCM sample for sample, and writes nothing for any other file.
- **enact-applies-picks.** `enact` copies the decisions file to `infrastructure/sound/decisions/` and, for each need
  whose rows marked Lock differ from its lock, locks those samples with `lock_by.sheet` naming that copy. A need whose
  marks equal its lock is not rewritten. A need with no row marked Lock keeps its lock (`LEFT` names it when it had
  one: a lock comes off only by `unlock`). Every note prints as `NOTE <need> <sample>: <text>`.

## DOES NOT SURVIVE (not promised)

- **hand-edit-of-generated.** A hand edit of a file in the three owned `SoundRoster/` folders is overwritten by
  the next publish; `check` names the difference first.
- **layered-hand-def.** A hand-written def with several subSounds is not patched: publish names it `LAYERED`. The
  roster models one layer; `scan-defs` takes every layer's clips as candidates and the first layer's fields as params.
- **inheritance.** `ParentName` inheritance and patches made by other files are not followed when reading a hand def.
- **def-names-outside-src.** `CLASH` looks only at hand-written defs under `src/`; a name that vanilla, a DLC or another
  loaded mod defines is found at game load, not here.
- **empty-needs-on-the-page.** A need with no candidate has nothing to mark and is left off the page (`page` counts
  them).
- **more-than-a-thousand-players.** Chromium keeps about 1000 live media players per page; the page uses
  `preload='none'`, so only the clips he plays make one.
- **two-clones-deploying.** A clone that has not pulled can deploy older files over newer ones; deploy from a clone at
  origin/main.
- **store-on-one-machine.** The bytes live in one machine's store. A command that needs bytes another machine holds
  says `NOBYTES` until `./sound sync HOST` has run.
- **wiring.** A published SoundDef plays only where a def or C# names it. The roster does not wire events; `ref`
  records where a design asks for the sound.
