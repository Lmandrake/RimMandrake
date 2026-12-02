# Boundary for scene and certificate deltas

Code lives in `src/RimMandrake/rimflow/rerun_relation.py` and
`src/RimMandrake/rimflow/judge_certificate.py`. This page extends the
[change relation](../../2026-11-21-rerun-only-related/boundary.md).
The checks are in `src/RimMandrake/rimflow/selftest_rerun_relation.py`.

Offline simulation: yes. Check selection and certificate evidence compare source and run records. Temporary Git
trees and synthetic verdicts exercise those decisions without a game, a deploy or a mod run.

## Accepts

- The current test table, stored run records and both commits of a source comparison.
- Python checks that name a function or a keyed scene, and C# checks that name an entry or whose declarations
  name what they exercise. A test that runs the full script can still declare that scope.
- A red-seen record for an explicit Python entry in the script invoked by its command. A new record stores an
  entry fingerprint. An earlier record can use its test file's Git blob when Git can recover it.

## Outside the boundary

- Arbitrary Python import-time effects, reflection, and C# calls with no readable anchor can prevent a narrow
  answer. The affected check runs when the relation is unreadable.
- C# red-seen evidence, checks without an explicit entry, and commands that launch through an unknown
  dispatcher keep the original content check. A changed command requires a matching proof. Green evidence
  still covers the full set of declared reads.

## Promises

- **keyed-module-write-follows-its-key.** A literal write immediately after a plain registry definition or
  another such write touches readers of that key and readers of the whole registry. Shared setup that can
  alter the write keeps the affected checks owed.
- **shared-module-effects-still-run.** A changed module statement with effects the relation cannot isolate keeps
  the affected checks owed. An unparsable scene file makes the relation unreadable for the checks that read it.
- **module-docstring-relates-only-to-its-readers.** A module docstring edit touches the checks that read it.
- **entry-anchors-in-its-own-file.** An explicit entry in the check's own file does not anchor a same-named
  function in another file.
- **import-setup-follows-the-scene.** An import local to a scene brings that module's setup to that scene.
  An import at module scope brings the setup to all checks using that module.
- **aliased-import-reaches-its-definition.** A check calling an imported function under its alias reruns
  when that function changes.
- **csharp-unknown-scope-is-local.** A C# check with an unreadable entry reruns when its source changes.
  An edit that changes only comments leaves a code check's row eligible to carry. An unanchored check
  that declares a read of the source text still reruns.
- **certificate-red-seen-follows-the-entry.** A sibling edit in an explicitly anchored test file preserves a red
  proof against the same command. A changed assertion, reached helper or shared setup still requires proof.
- **first-version-plans-all-checks.** A table without prior rows plans all its in-game checks.
