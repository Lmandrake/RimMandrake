A mutation runner (mutate_jawarules_fuzz.py and its kind) writes each fault into the source file in place and restores it at the end. A build of the same mod started meanwhile compiles a planted fault into the DLL and stamps it. Run the build after the mutation run has ended, never beside it.
home: skills/mutate-your-checker/SKILL.md
