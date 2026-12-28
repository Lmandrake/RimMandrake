A crash of the machine can leave a file that was just written and renamed on D: at its full size with only zero bytes (account_resets/latest.json, 2026-12-27 11:58 PM PST: 49,554 zero bytes; the last append of series.jsonl too). os.replace alone does not stop this: call os.fsync on the temporary file before the rename, and keep the state of the pass before when the state cannot be rebuilt. A JSONDecodeError at line 1 column 1 (char 0) after a reboot: count the zero bytes first.

A state file written without fsync before its rename is full of NUL bytes after a machine crash, and a program that refuses such a state stops for good: move the file aside and start new. Write a state file with fsync before os.replace.
home: infrastructure/state/facts/tool_traps.md
