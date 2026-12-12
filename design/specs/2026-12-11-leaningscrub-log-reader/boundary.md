# LeaningScrub preflight reads its offline evidence format

Code: `design/concepts/LeaningScrub/version/pilot_throwaway/preflight_leaningscrub_stage2.py`,
`design/concepts/LeaningScrub/version/pilot_throwaway/selftest_preflight_log.py`.
Tests of the same names: `design/concepts/LeaningScrub/version/pilot_throwaway/selftest_preflight_log.py`.

## Promises

- **plain-and-gzip-diagnostics-agree.** The C16 failed-test diagnostic reads the
  complete lines of either historical text logs or the maker's new lossless gzip
  logs. Missing log names, absent files and directories yield no lines, leaving
  the recorded return code and last reading to describe the failure.

The maker writes gzip after a run generated about 16 MB of raw text. A preflight
that decodes gzip bytes as text loses the failing lines and prints meaningless
characters. The reader changes format decoding, never the green/red decision.

## Accepts

UTF-8 text and gzip-compressed UTF-8 output, with replacement of invalid UTF-8 as
in the prior reader. A corrupt gzip stream is an instrument error.

Offline simulation: yes. Temporary logs exercise the actual reader extracted by
AST, without executing the Stage 2 preflight's unrelated dump/ledger reads.
