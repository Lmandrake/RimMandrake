# Canonical copied build metadata

Code: `src/RimMandrake/Utils/winbuild.py`, `src/RimMandrake/Utils/selftest_winbuild_stamp_line_endings.py`.
Tests: `src/RimMandrake/Utils/selftest_winbuild_stamp_line_endings.py`.
Command: `python3 src/RimMandrake/Utils/selftest_winbuild_stamp_line_endings.py`.

## PROMISES

- **copy_text_metadata_canonically**: Copy-back preserves every binary DLL byte and every stamp value, using LF for generated .dll.srchash text. A pair the build did not change keeps its destination bytes, line endings included, so a no-op build leaves no diff in the clone and never replaces a newer peer DLL or its stamp values. Writes remain atomic under the existing clone copy lock.

Offline simulation: yes. Temporary stage/repository pairs vary CRLF/LF metadata, binaryCRLF bytes, changed output and unchanged staged input with newer destination bytes. Allowed lost DLL bytes, changed stamp values and overwritten newer peers are zero. No compiler, game, bridge or deployment is used.

The actual MSBuild producer emits platform-native CRLF on Windows. The repository whitespace guard rejects those returned stamp lines. Copy-back is the cross-platform text boundary; callers do not repair individual generated stamps by hand.
