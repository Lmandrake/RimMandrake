On macOS, a selftest that builds a git repo under tempfile.TemporaryDirectory() and runs tweak.py fails with 'absent or traverses a symlink', because /var is a symlink to /private/var; set TMPDIR to os.path.realpath(tempfile.gettempdir()) to reach the next check (offline Tweak then refuses without bwrap/strace). Neither failure is a code fault.
item: RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT
home: NONE
