# The old pipeline as it stood when it was retired (December 27, 2026)

This tag, `old-pipeline`, is the whole RimMandrake repository on the evening the Maturation Pipeline and its machinery were retired,
with everything that lived outside git packed beside this page in `state.tar.xz`.

**From any clone of RimMandrake, one command:**

    ./old-pipeline find WORD         files of the old pipeline whose name or text holds WORD
    ./old-pipeline show PATH         print one file as it stood
    ./old-pipeline open [FOLDER]     the whole of it, without art, in a folder of its own, with its settings, history and timers unpacked

**Without that command** (it is only a wrapper of plain git): `git fetch origin tag old-pipeline`, then `git show old-pipeline:PATH`.
Do not clone the tag: the repository carries all the art, and a clone takes long. In the folder that `open` makes, this page is `OLD_PIPELINE/RESTORE.md`.

**To run it again** (three things live outside git; all three are in `state/`):

1. Settings and switches: copy `state/control/control.db` to `~/.local/state/rimmandrake/control/control.db`. To look at it first without
   touching the live one: `RM_CONTROL_DB=$PWD/state/control/control.db ../pipe show`. All Maturation mods stand stopped in it, by the order of Dec 19.
2. Run history: copy `state/dispatcher/*` to `D:\ClaudeWork\rimmandrake\dispatcher\`.
3. Timers: copy the `.timer` and `.service` files of `state/units-archmagi/` (or `state/units-guardian/`) to `~/.config/systemd/user/`, run
   `systemctl --user daemon-reload`, then `systemctl --user enable --now <name>.timer` for each one you want. `ENABLED.txt` says which stood enabled.
   The services run from `~/rm/dispatch`: that clone must stand on this tag, or on code that still has the pipeline.

Not packed: logs of single runs and game files.
Three timers were already switched off some minutes before the pack (quiet scan, outside reviewer keeper, outside review lander); their files are here.
Code at retirement: commit 9da245c288dd17728f53e89f78845f9cbf687ef4.
