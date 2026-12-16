# BOUNDARY: a docstring or a comment is not brief text, so its edit does not reset a judge's calibration

Code: `src/RimMandrake/rimflow/brief_text.py` (the bytes of a brief file that the calibration hash reads). Caller:
`refusal_contract.brief_hash`. Item `RIMMANDRAKE_RECALIBRATE_COVERAGE_JUDGE_A_DOCSTRING_RESET_IT`, written 2026-11-24.
Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_brief_text.py`.

Why: commit 6cfd21b97c (2026-11-24) changed two docstring lines of `coverage_judge.py`. No model reads them. The coverage
judge's row read UNTESTED from then on, so its refusals bound nobody, and nothing said so.

## ACCEPTS (the only inputs this is built for)

- **a-brief-file.** A repo-relative path and its bytes. A `.py` file is read as Python source. Any other file is a
  prompt, a corpus or data, and every byte of it counts.
- **a-reached-brief-entry.** An entry `path.py::root,root` (`refusal_contract.brief_hash` splits it). Only the
  module-level statements that the roots reach by name count, after the docstring, comment and blank-line rules above.
  Why: commit 5f4fe4ae20 (2026-12-03) changed only the fixer's prompt in `run_card_remediation` of `judge_beside.py`.
  No look judge runs that code, and the four look rows read UNTESTED, so Ignition's blind-round refusal
  `LOOK-Ignition-blind_round-1-14ee9c` started no repair. Item `RIMMANDRAKE_RECALIBRATE_LOOK_JUDGE_BRIEFS_IGNITION_PAUSED_ON_UNTESTED`.

## DOES NOT SURVIVE (not promised)

- **a-docstring-read-from-another-file.** A prompt that takes `module.__doc__` of a brief file from another module, or
  that tells the judge to read the `.py` file itself. No brief on the registry does either (read 2026-11-24).
- **a-name-reached-only-by-text.** In a reached entry, code that a root reaches only through `getattr`, `globals()`,
  an import of its own module, or another module that calls back into the file. An edit of it keeps the hash. Name such
  code as a root.
- **an-edit-of-live-code.** Any change to a code line resets the calibration, also when the model would not see it
  (a renamed variable, a moved blank inside a line).

## PROMISES (each one is owed a check of the same name)

- **a-docstring-edit-keeps-the-hash.** An added, edited or removed module, class or function docstring does not move it.
- **a-comment-or-blank-line-edit-keeps-the-hash.** The same for a comment and for a blank line between code lines.
- **a-prompt-string-edit-moves-the-hash.** An edit inside any other string moves the hash, also one that looks like a
  comment (`# ...`), a blank line in a triple-quoted string, or a blank line in a triple-quoted f-string.
- **a-code-edit-moves-the-hash.** An edit of a code line moves the hash.
- **a-docstring-the-program-reads-counts.** In a file that reads a `__doc__` anywhere but a `print(...)` or an
  argparse `description=`/`epilog=`, or that calls `getdoc`, `getsource` or `getsourcelines`, every byte counts.
- **a-file-that-does-not-parse-counts-whole.** Source that Python cannot parse counts byte for byte.
- **a-non-python-brief-counts-whole.** Every byte of a `.md` or `.json` file counts.
- **the-docstring-commit-of-2026-11-24-keeps-the-hash.** `coverage_judge.py` as it was before and after that commit's
  edit (its two docstring lines) hashes the same, and a one-word edit of its prompt does not.
- **an-edited-docstring-leaves-the-row-calibrated.** `refusal_contract.status` reads CALIBRATED and `stale` reads False
  after a docstring edit of a brief's `.py` file. After a prompt edit, `status` keeps CALIBRATED and `stale` reads True.
- **an-edit-the-look-never-reaches-keeps-the-hash.** In a reached entry, an edit of a statement that no root reaches
  (another function's prompt, a constant only it reads, the `__main__` guard) does not move the hash.
- **an-edit-the-look-reaches-moves-the-hash.** In a reached entry, an edit of a root, of a function or a constant that
  a root reaches by name, of an import alias that it uses, or of a module setup statement (a loop, an if, a call at
  module level) moves the hash.
- **a-root-that-is-not-defined-counts-the-whole-file.** A root that the file does not bind at module level makes the
  whole file count, as if the entry named no root. A star import does the same.
- **a-reached-docstring-edit-keeps-the-hash.** The docstring and comment rules hold inside a reached entry.
- **the-fixer-prompt-commit-5f4fe4ae20-keeps-the-look-hash.** `judge_beside.py` before and after 5f4fe4ae20 hashes
  the same under `::prepare,look`, and an edit of `JUDGE_INSTRUCTIONS` or of the lane-2 prompt moves it.
- **a-brief-file-is-made-once-across-ticks.** Inside a tick scope that keeps values across ticks
  (`tick_scope.kept_dir`, the 60 s maturation dispatch tick), the counted bytes of a brief entry whose file bytes,
  roots, this module's code and the interpreter version are unchanged are made once and served from
  `<kept_dir>/brief_text.pickle`; a changed file is made again, and the bytes equal those made outside any scope. The
  store holds one slot per brief entry (path and roots). Added by waste read 153, 2026-12-16.
