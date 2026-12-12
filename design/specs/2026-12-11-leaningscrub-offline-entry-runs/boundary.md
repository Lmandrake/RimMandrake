# LeaningScrub table maker runs offline scene entries

Code: `design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py`, `design/concepts/LeaningScrub/version/pilot_throwaway/selftest_make_test_table.py`

## Parts

- `design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py`
- `design/concepts/LeaningScrub/version/pilot_throwaway/selftest_make_test_table.py`

## Accepts

A test row has a Python file and an optional entry name. An offline row with an
existing entry runs that entry. Live entries remain unrun during table construction.

## Promises

- **offline-scene-entries-run.** The offline command includes the row's entry argument;
  each entry gets a distinct log. Exit 0 records PASS and exit 1 records FAIL.
  A real repo run records its command and the certificate input-build hash read before execution.

- **certified-runs-are-reused.** A table rebuild keeps a green certified run only when
  its command and current input build match. Changed inputs, commands and red runs execute again.

- **offline-output-is-lossless-compressed.** Each executed offline command writes
  its complete stdout/stderr to gzip. Decompression returns the same output; the
  record's last line does not replace it. A current certified text log is copied
  losslessly to gzip when reused, and the original text remains in place. Timed-out
  commands retain both partial stdout and stderr, including byte-valued
  TimeoutExpired outputs decoded as UTF-8 with replacement for invalid text, and
  record FAIL with rc timeout. The hang guard is the same named
  judge_certificate.RUN_TIMEOUT_S used when the certificate runs these offline
  commands; table construction imposes no separate shorter deadline.

- **table-build-records-offline-scene-runs.** Table construction executes offline
  entries and leaves live entries unexecuted. Captured-observation entries in the
  separate suite get executable Python commands.

The main selftest produced about 16 MB and 191,000 lines of raw output during the
2026-12-11 Stage 3 batch. Lossless compression preserves every byte without adding
an evidence limit or repeatedly committing that raw text.

## Does not survive

These runs measure the current files. The certificate stamps and verifies build identity.
The maker does not launch a game or decide whether an exploration is acceptance.
Offline simulation: yes; subprocess fixtures execute both exit readings without a game.
