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

## Does not survive

These runs measure the current files. The certificate stamps and verifies build identity.
The maker does not launch a game or decide whether an exploration is acceptance.
Offline simulation: yes; subprocess fixtures execute both exit readings without a game.
