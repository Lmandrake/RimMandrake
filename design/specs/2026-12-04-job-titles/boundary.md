# BOUNDARY: every model job carries a title in plain words, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/job_title.py` (the one door that builds and checks a job title); the title reader in
`src/RimMandrake/Utils/launch_permissions.py` (`title_scan`, `launch_permissions.py titles`); each Claude start in the
tree, which passes `JT.title_args(...)`. Item: `RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES`.
Each promise has a check of the same name in `src/RimMandrake/rimflow/selftest_job_title.py`.

The owner, 2026-12-04: "I must insist that you modify whoever is sending job titles like "rm-gprose-fa2hzck-82" to do
better. Jobs should be clearly labeled with their intention and some clarifying details. No garbage names, ever."

What happened. His list of Claude sessions (the phone and claude.ai/code) shows each job by its title (`--name`). A job
with no title shows the name of its working folder. The guiding prose reader (`guiding_prose.py ask_model`) started
`claude -p` with no `--name`, in a temp folder that `tempfile` named `rm-gprose-<random>`. In the week to 2026-12-04 the
Claude session records on Archmagi also held untitled jobs in folders such as `acct-usage-<random>` (the account usage
reading), `blind-tar-refinery-facings-r1-<random>` (the blind picture reader), `judge-looks-Ignition-blind-...` (the
judge beside the game) and `look-calibration-<random>-room-<random>`.

## The rule

A title says what the job does (its intention) and one detail that tells it from its siblings: the file, the item, the
mod, the stage. The form is `<Intention>: <detail>`, for example `Prose check: debug_process.md for the publish door`.
A title is never only a prefix with random characters, a hash, a pid or a clock number.

The measure (`job_title.faults`): a title holds at least three words. A word is a run of letters, at least two long,
with a vowel (`Prose`, `debug`, `BENCH`). A run of mixed letters and digits (`fa2hzck`), a number, a hash and a short
run with no vowel (`rm`, `md`) are not words. So `rm-gprose-fa2hzck-82` (one word) and `FINDINGS JUDGE 2026-12-04` (two
words and a clock number) fail, and `DETACHED BENCH RIMMANDRAKE_FIX_X` passes.

## ACCEPTS (the only inputs this is built for)

- **a-caller-title.** A call `title(intention, detail)`, `title_args(intention, detail)` or `folder_prefix(intention,
  detail)` from a Python start, or `job_title.py name "<intention>" "<detail>"` from a shell start. Each part is text or
  None.
- **a-tracked-claude-start.** Each start of a Claude session that the launch reader of `launch_permissions.py` finds in
  a file that git tracks (an argv, a command line, a command text in a brief).

## DOES NOT SURVIVE (not promised)

- **a-seat-window.** A start that carries `--remote-control` opens a named seat window (CONDUCTOR, MESSENGER, AGENT
  BENCH). Its title is the seat's name, which the owner calls it by. The title reader does not count it.
- **the-shipped-game.** The game's own call on a player's machine (`OracleKernel.cs`) is the player's CLI, not a job of
  this repo.
- **the-one-launcher.** `claude_bounded.sh` passes its caller's arguments through. Its callers carry the title.
- **codex-and-agy.** `codex exec` and `agy` take no title flag (their `--help`, 2026-12-04), and their jobs do not show
  in his list of Claude sessions. The title reader does not count them. A pipeline prompt sent to agy begins with its
  title instead (promise `a-prompt-begins-with-its-title`); no program finds an agy start that lacks it. Where such a start makes a temp folder, the
  folder is named in words with `folder_prefix`.
- **a-title-that-lies.** The measure reads the form of a title, not its truth. A title in plain words that names the
  wrong file passes.
- **a-start-the-reader-cannot-see.** A start that the launch reader does not find (a command assembled at run time from
  parts that it cannot follow) is not counted. The reader's own blind spots are those of `launch_permissions.py`.

## PROMISES (each one is owed a check)

- **garbage-titles-fail.** `faults` returns at least one fault for an empty title, `rm-gprose-fa2hzck-82`, a hash, a
  pid, a clock number and a prefix with a clock number. It returns none for a title with an intention and a detail in
  words.
- **a-good-title-is-kept.** `title(intention, detail)` returns `<intention>: <detail>` unchanged when it passes, and
  writes no note.
- **a-bad-title-is-repaired-and-the-job-starts.** `title` never raises and never returns a failing title. For a
  failing title it builds one from the caller's module and function in words, keeps every word of the given parts,
  writes one `NOTE:` line on stderr that names the caller and the fault, and returns the repaired title.
- **title-args-are-the-name-flag.** `title_args(intention, detail)` returns `["--name", title(intention, detail)]`.
- **a-prompt-begins-with-its-title.** `titled(prompt, intention, detail)` returns the checked title as the first line and
  the prompt after it, unchanged. Gemini's list shows a conversation by that line. `files_detail(paths)` returns the
  detail `<first file> and N more`. `agy_transport.prompt_argument` moves a long prompt to a file. The short argument that
  names the file then begins with the prompt's first line, when that line has at most 200 characters.
- **folders-are-named-in-words.** `folder_prefix(intention, detail)` returns a prefix of lower-case words and hyphens,
  for `tempfile`, built from the same title, at most 60 characters long.
- **the-shell-door.** `job_title.py name "<intention>" "<detail>"` prints the checked title on one line, exit 0, and
  repairs a failing one as `title` does.
- **a-start-without-the-door-is-red.** The title reader reads UNTITLED for a Claude start that does not carry a call of
  `title_args` (Python argv), or a `--name` whose value is not built by `job_title.py` or does not pass `faults` (a
  shell line or a command text). A literal `--name` in a Python argv is UNTITLED: it does not go through the door. A
  start that carries `--remote-control` is not counted.
- **every-start-in-this-tree-is-titled.** At `./publish` the style door reads the changed files' starts
  (`style_door.launches`, the same read as the effort scan); a change to `launch_permissions.py` or to a module the starts
  call into (`launch_permissions.FOLLOWED`) runs the whole-tree row `launch_permissions.py launches`, which the nightly
  also runs. Each is red on an UNTITLED or a COULD NOT LOOK. The selftest reads a planted start and the starts its brief
  named; with the door taken out of a file whose starts carry it, that file reads red.
- **the-prose-reader-is-titled.** `guiding_prose.ask_model` starts its job with `--name "Prose check: <file> ..."` and
  its temp folder starts with words, not `rm-gprose-`.

## LIMITS

- `folder_prefix` keeps at most 60 characters. Danger: a folder name component over 255 bytes fails `mkdir` on ext4 and
  NTFS; a detail can be a long path. 60 leaves room for the random suffix and for the session record's folder, which
  Claude Code builds from the whole path.

## Offline simulation: yes

The selftest runs the real door and the real title reader on planted sources and on the starts its brief named (the
tree is read by the style door and the `launches` row). It does not start a model. One real start of the prose reader was read from its process arguments on 2026-12-04 (the item's notes).
