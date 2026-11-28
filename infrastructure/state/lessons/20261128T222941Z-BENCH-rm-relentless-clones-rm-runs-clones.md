~/rm/relentless/clones and ~/rm/runs/clones are one directory reached by two paths (same inode, not a symlink), so Path.resolve() does not join them: a check for 'is this path in the pool' must name both roots (serve_gated.helper_clone_roots).
item: RIMMANDRAKE_SERVE_HELPER_SHEETS_OFF_POOL_CLONES_TWO_PINNED_TODAY
