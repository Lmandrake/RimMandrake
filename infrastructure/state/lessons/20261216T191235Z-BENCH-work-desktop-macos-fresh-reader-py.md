On the Work Desktop (macOS), fresh_reader.py read can run longer than 10 minutes under load (a waste read on 2026-12-16 at load average ~20 needed more than 600 s); a foreground Bash call with the 600 s cap gets killed mid-read and leaves its temp control store behind. Run it in the background with a limit of an hour, and delete the RM_CONTROL_DB copy after.
home: NONE
