A test that waits for a file to exist and then reads it can read it empty: the writer opens the file before it writes. Path('') is the cwd and always exists, so a check on that path passes or fails at random. Wait for the content, or have the writer write by rename.
item: RELAPSE_DISK_FIX_DIED_TWICE
home: NONE
