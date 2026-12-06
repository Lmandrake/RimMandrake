Any rimflow module that modcheck imports also runs under Windows python.exe (SteveDesktop and Archmagi test lanes). There, a top-level 'import fcntl' kills the whole run with no sheet, and '~' expands to C:\Users\<user>, so a reader never sees a WSL-home state file unless WSLENV hands it the path with /p. Import Unix-only modules inside the function that needs them, and pass state paths through WSLENV (worker.control_copy_env).
item: HARNESS_REPAIR_CAUSE_4E52E202_3
home: skills/rimworld-modding/references/project-engine-facts.md
