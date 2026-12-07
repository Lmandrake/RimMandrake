# Polish

- `src/RimMandrake/Utils/scene.py` `_pathspec_chunks`: splits `accept_paths` by length without keeping `:(top,exclude,glob)...` pathspecs attached to every chunk. risk: an exclude-only final chunk scans the whole repo and breaks `unrelated-changes-keep-identity`. Earlier chunks also run without exclusions. (Untouched here: `scene.py` is already FLAGGED by `BENCH`.)
