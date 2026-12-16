On drive D (/mnt/d, from WSL) an open() that lands inside an os.replace of the same path gets FileNotFoundError for some ms (probe 2026-12-16: 191 of 3750 reads, longest 16 ms). A reader of a file that another program replaces there reads it once more (monitor_read.read_with_retry) before it says it cannot see.
home: infrastructure/state/facts/instrument_traps.md
